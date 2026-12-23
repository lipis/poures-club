"""What a Slam tells people, and when.

The same rule as challenges: a phone notification first (push.py), and the
email only when no device of theirs took it. Members turn the emails off
with the Slam switch on /profile/. A demo Slam never tells anyone anything.

Everything runs in deferred tasks: queue() fans a kind of message out to
its players, one small task each, written in each member's language."""

import logging

import flask
from google.appengine.ext import deferred

import club_mail
import config
import i18n
import model
import push
import slam_race
import slam_store
import slams


def queue(slam_db, kind, user_ids=None, delay=0, **data):
  """Sends `kind` to the players in user_ids, after `delay` seconds. None:
  every active player of the Tennis club (whoever runs the Slams for
  'short'). What is still true is checked again when it goes out."""
  if slam_db.demo:
    return
  deferred.defer(send_all, slam_db.key, kind, user_ids, data, _countdown=delay)


def queue_events(slam_db, events, delay=0, quiet=()):
  """slams.events() -> notifications. quiet: players who are told what
  happened some other way (a wildcard, an alternate): no "you play ..." for
  them from here."""
  for event in events:
    if event['kind'] == 'pair':
      queue(
        slam_db,
        'pair',
        [user_id for user_id in (event['a'], event['b']) if user_id not in quiet],
        delay,
        slot=event['slot'],
        a=event['a'],
        b=event['b'],
      )
    elif event['kind'] == 'walkover':
      queue(slam_db, 'walkover', [event['winner']], delay, slot=event['slot'], out=event['out'])
    elif event['kind'] == 'champion' and event['champion'] is not None:
      queue(
        slam_db, 'champion', None, delay, champion=event['champion'], runner_up=event['runner_up']
      )
      if slam_db.fee:
        queue(slam_db, 'settle', slam_db.entrants, delay, champion=event['champion'])


def send_all(slam_key, kind, user_ids, data):
  club_mail.ensure_config()
  slam_db = slam_key.get()
  if not slam_db or slam_db.demo:
    return
  if user_ids is None:
    if kind == 'short':
      user_dbs = [
        u for u in model.User.query(model.User.active == True) if slam_store.can_manage(u)
      ]  # noqa: E712
    else:
      user_dbs = [u for u in model.User.players() if u.active]
    user_ids = [user_db.key.id() for user_db in user_dbs]
  if kind == 'open':
    # Whoever has a default place hears about that instead.
    user_ids = [user_id for user_id in user_ids if user_id not in slam_db.invited]
  for user_id in user_ids:
    deferred.defer(send_one, slam_key, kind, user_id, data)


def send_one(slam_key, kind, user_id, data):
  club_mail.ensure_config()
  slam_db = slam_key.get()
  user_db = model.User.get_by_id(user_id)
  if not slam_db or slam_db.demo or not user_db or not user_db.active:
    return
  with push.in_lang(user_db):
    message = build(slam_db, kind, user_db, data)
  if not message:
    return
  title, body, url = message
  if push.send(user_db, title, body, url, tag='slam-%s-%s' % (slam_key.id(), kind)):
    logging.info(
      'mail.skip kind=slam slam=%s what=%s user=%s reason=push', slam_key.id(), kind, user_id
    )
    return
  if not club_mail.wants(user_db, 'slam'):
    return
  subject, html, text = email(slam_db, user_db, title, body, url)
  club_mail.send(user_db, subject, html, text)


def queue_setup(year):
  """Asks whoever runs the Slams to set the Poures Finals of a year's Race
  up. Returns how many are asked."""
  user_dbs = [u for u in model.User.query(model.User.active == True) if slam_store.can_manage(u)]  # noqa: E712
  for user_db in user_dbs:
    deferred.defer(send_setup, user_db.key.id(), year)
  return len(user_dbs)


def send_setup(user_id, year):
  club_mail.ensure_config()
  user_db = model.User.get_by_id(user_id)
  if not user_db or not slam_store.can_manage(user_db) or slam_store.finals(year):
    return
  _ = i18n.gettext
  with push.in_lang(user_db):
    title = _('Ώρα να στηθούν τα Finals του Race {year}', year=year)
    body = _(
      'Διάλεξε αν θα παίξουν οι {a} ή οι {b} πρώτοι του Race και όρισε την ώρα της κλήρωσης.',
      a=slam_race.PLACES[0],
      b=slam_race.PLACES[1],
    )
    button = _('Στήσε τα Finals')
    url = flask.url_for('slam_create', finals=1)
  if push.send(user_db, title, body, url, tag='slam-finals-%d' % year):
    logging.info('mail.skip kind=slam what=setup user=%s reason=push', user_id)
    return
  if not club_mail.wants(user_db, 'slam'):
    return
  # No Finals yet to show on the card: one that is never saved stands in.
  subject, html, text = email(
    model.Slam(name=slam_store.finals_name(year)), user_db, title, body, url, button
  )
  club_mail.send(user_db, subject, html, text)


def email(slam_db, user_db, title, body, url, button=None):
  """(subject, html, text) of a Slam email: the notification as a card.
  button: what its button says when the link isn't the Slam's page."""
  return club_mail.render(
    user_db,
    'slam',
    'slam',
    subject=title,
    title=title,
    body=body,
    slam_db=slam_db,
    url=url,
    button=button,
  )


def sample_email(user_db, other_db, lang=None):
  """For Admin > Emails: "you play ..." for the Slam that is on, or for a
  made-up one that is never saved. Every Slam email is the notification as
  a card, so this one shows them all."""
  from main import app

  _ = i18n.gettext
  slam_db = slam_store.current() or model.Slam(name='Poures Open')
  with app.app_context(), app.test_request_context('/', base_url=config.CANONICAL_ROOT):
    lang = lang or user_db.lang
    flask.g.lang = lang if lang in i18n.LANGUAGES else i18n.DEFAULT
    title = _('{name}: παίζεις με {opponent}', name=slam_db.name, opponent=nick(other_db))
    body = _(
      '{round}. Κανονίστε το ματς μόνοι σας και καταγράψτε το όπως πάντα.',
      round=_(slams.round_name(0, 2)),
    )
    url = flask.url_for('slam_view', ref=slam_db.ref) if slam_db.key else flask.url_for('slam_list')
  return email(slam_db, user_db, title, body, url)


###############################################################################
# The words
###############################################################################
def nick(user_db):
  return (user_db.nickname or user_db.name) if user_db else '?'


def listed(names):
  """'a, b και c', in the current language."""
  if len(names) < 2:
    return ''.join(names)
  return i18n.gettext('{names} και {last}', names=', '.join(names[:-1]), last=names[-1])


def saved_text(found):
  """What to tell whoever just logged a match that counts for a Slam, in
  the current language. found is what slam_store.match_saved() returned."""
  _ = i18n.gettext
  slam_db, key, spot = found
  # The plan is enough to name the round: no need to work the bracket out.
  plan = slams.plan_of(slam_db.field)
  round_index, spec = next(
    (index, spec) for index, specs in enumerate(plan) for spec in specs if spec['key'] == key
  )
  label, blanks = slams.round_label(plan, round_index)
  text = _('Μετράει για το {name}: {round}.', name=slam_db.name, round=_(label, **blanks))
  state, winner = spot[2], spot[3]
  if state == slams.SUSPENDED:
    return text + ' ' + _('Έμεινε στη μέση: το επόμενο ματς σας τον συνεχίζει.')
  if state == slams.DONE and winner is not None and spec['part'] != 'group':
    loser = spot[1] if spot[0] == winner else spot[0]
    names = slam_store.people([winner, loser])
    if spec['part'] == 'final':
      return text + ' ' + _('{player} πήρε το Slam!', player=nick(names.get(winner)))
    text += ' ' + _('{player} προκρίνεται.', player=nick(names.get(winner)))
    if spec['part'] == 'main' and slams.format_of(slam_db.draw) == slams.DOUBLE:
      # Not out yet: the first defeat only sends you to the second bracket.
      text += ' ' + _('{player} συνεχίζει στο Second chance.', player=nick(names.get(loser)))
    return text
  return text


def when(slam_db):
  """(date, time) of the draw in Athens, as text; Nones with no date yet."""
  if not slam_db.draw_at:
    return None, None
  local = slam_store.to_local(slam_db.draw_at)
  return i18n.format_date(local.date()), local.strftime('%H:%M')


def build(slam_db, kind, user_db, data):
  """(title, body, url) for user_db in the current language, or None when
  there's nothing to say to them (any more)."""
  _ = i18n.gettext
  me = user_db.key.id()
  name = slam_db.name
  url = flask.url_for('slam_view', ref=slam_db.ref)
  date_text, time_text = when(slam_db)

  if kind == 'open':
    if slam_db.status != 'open':
      return None
    if slam_db.finals_year:
      return (
        _('Έρχεται το {name}', name=name),
        _(
          'Παίζουν οι {n} πρώτοι του Race. Κλήρωση {date} στις {time}.',
          n=slam_store.default_count(slam_db),
          date=date_text,
          time=time_text,
        ),
        url,
      )
    return (
      _('Νέο Slam: {name}', name=name),
      _('Οι συμμετοχές άνοιξαν. Κλήρωση {date} στις {time}.', date=date_text, time=time_text)
      if date_text
      else _('Οι συμμετοχές άνοιξαν. Η κλήρωση θα ανακοινωθεί, ανάλογα με το ποιοι παίζουν.'),
      url,
    )

  if kind == 'dated':
    # The draw got its date: everyone hears it, but not who set it.
    if slam_db.status != 'open' or not date_text or me == data.get('by'):
      return None
    title = _('{name}: κλήρωση {date} στις {time}', name=name, date=date_text, time=time_text)
    if me in slam_db.signed:
      return title, _('Ζωντανά στη σελίδα του Slam.'), url
    if me in slam_store.holders(slam_db):
      return title, _('Επιβεβαίωσε τη θέση σου ως τότε, αλλιώς μένεις εκτός.'), url
    return title, _('Προλαβαίνεις να δηλώσεις συμμετοχή ως τότε.'), url

  if kind == 'default':
    if slam_db.status != 'open' or me in slam_db.signed or me in slam_db.declined:
      return None
    if slam_db.finals_year:
      if me not in slam_store.holders(slam_db):
        return None  # the place went back up the Race since
      return (
        _('{name}: προκρίθηκες!', name=name),
        _(
          'Επιβεβαίωσε ότι παίζεις πριν την κλήρωση ({date}, {time}), αλλιώς μένεις εκτός.',
          date=date_text,
          time=time_text,
        ),
        url,
      )
    return (
      _('{name}: έχεις θέση λόγω κατάταξης', name=name),
      _(
        'Επιβεβαίωσέ τη πριν την κλήρωση ({date}, {time}), αλλιώς μένεις εκτός.',
        date=date_text,
        time=time_text,
      )
      if date_text
      else _('Επιβεβαίωσέ τη πριν την κλήρωση, αλλιώς μένεις εκτός. Η ημερομηνία θα ανακοινωθεί.'),
      url,
    )

  if kind == 'reminder':
    if slam_db.status != 'open':
      return None
    title = _('{name}: κλήρωση σε 1 ώρα', name=name)
    holders = slam_store.holders(slam_db)
    if me in slam_db.signed and (me in holders or not slam_db.finals_year):
      return title, _('Στις {time}, ζωντανά στη σελίδα του Slam.', time=time_text), url
    if me in holders:
      return (
        title,
        _('Επιβεβαίωσε τη θέση σου ως τις {time}, αλλιώς μένεις εκτός.', time=time_text),
        url,
      )
    if slam_db.finals_year:
      # Nobody signs up for the Finals: everyone else comes to watch.
      return title, _('Στις {time}, ζωντανά στη σελίδα του Slam.', time=time_text), url
    return title, _('Προλαβαίνεις να δηλώσεις συμμετοχή ως τις {time}.', time=time_text), url

  if kind == 'draw':
    if slam_db.status not in ('open', 'draw'):
      return None
    order = slam_store.honour_order(slam_db)
    if order and order[0] == me and not slam_db.draw_started:
      return (
        _('{name}: το κουμπί της κλήρωσης είναι δικό σου', name=name),
        _('Μπες και πάτα το. Όλη η κλήρωση κρατάει {n} λεπτά.', n=slams.DRAW_WINDOW // 60),
        url,
      )
    return _('{name}: η κλήρωση ξεκινά', name=name), _('Δες τη ζωντανά τώρα.'), url

  if kind == 'short':
    if slam_db.status != 'open':
      return None
    return (
      _('{name}: δεν έγινε η κλήρωση', name=name),
      _('Χρειάζονται τουλάχιστον {n} παίχτες. Όρισε νέα ώρα κλήρωσης.', n=slams.MIN_PLAYERS),
      url,
    )

  if kind == 'wildcard' and slam_db.status == 'open':
    if me not in slam_db.signed or me not in slam_db.wildcards:
      return None  # out again since
    return (
      _('{name}: πήρες wildcard', name=name),
      _('Είσαι μέσα. Κλήρωση {date} στις {time}.', date=date_text, time=time_text)
      if date_text
      else _('Είσαι μέσα. Η ημερομηνία της κλήρωσης θα ανακοινωθεί.'),
      url,
    )

  if not slam_db.draw_done:
    return None
  rounds = slam_store.bracket(slam_db)

  def round_text(slot):
    label, blanks = slams.round_label(rounds, slot['round'])
    return _(label, **blanks)

  def next_up():
    """What is in front of a player who just got a place."""
    mine = [slot for slot in slams.open_slots(rounds) if me in (slot['a'], slot['b'])]
    others = [slot['b'] if slot['a'] == me else slot['a'] for slot in mine]
    if not others:
      return _('Περιμένεις αντίπαλο.')
    names = slam_store.people(others)
    return _(
      'Παίζεις με {names}. Κανονίστε τα ματς μόνοι σας και καταγράψτε τα όπως πάντα.',
      names=listed([nick(names.get(other)) for other in others]),
    )

  if kind == 'wildcard':
    if slam_db.status != 'playing' or me not in slam_db.entrants:
      return None
    return _('{name}: πήρες wildcard', name=name), _('Είσαι μέσα.') + ' ' + next_up(), url

  if kind == 'alternate':
    out = data.get('out')
    if slam_db.status != 'playing' or me not in slam_db.entrants:
      return None
    body = next_up()
    if slam_db.fee:
      body += ' ' + _('Η συμμετοχή των {fee} € είναι πια δική σου.', fee=slam_db.fee)
    return (
      _(
        '{name}: μπαίνεις στη θέση του {player}',
        name=name,
        player=nick(slam_store.people([out]).get(out)),
      ),
      body,
      url,
    )

  if kind == 'replaced':
    player = data.get('player')
    if me in slam_db.entrants or player not in slam_db.entrants:
      return None
    body = _('Όσα έπαιξες μένουν και μετράνε για τη θέση.')
    if slam_db.fee:
      body += ' ' + _('Τη συμμετοχή την αναλαμβάνει εκείνος: δεν χρωστάς τίποτα.')
    return (
      _(
        '{name}: {player} παίζει στη θέση σου',
        name=name,
        player=nick(slam_store.people([player]).get(player)),
      ),
      body,
      url,
    )

  if kind == 'drawn':
    slot = slams.first_stop(rounds, me)
    if not slot:
      return None
    if slot['part'] == 'group':
      # Everyone in the group is an opponent: name them all, in table order.
      others = [
        row['player']
        for row in slams.group_table(
          slams.group_slots(rounds, me), slam_db.dropped, slam_db.entrants
        )
        if row['player'] != me
      ]
      names = slam_store.people(others)
      return (
        _('{name}: βγήκαν τα Groups', name=name),
        _(
          '{group}: παίζεις με {names}. Κανονίστε τα ματς μόνοι σας και καταγράψτε τα όπως πάντα.',
          group=round_text(slot),
          names=listed([nick(names.get(other)) for other in others]),
        ),
        url,
      )
    other = slot['b'] if slot['a'] == me else slot['a']
    names = slam_store.people([other] if other is not None else [])
    if other is not None:
      return (
        _('{name}: παίζεις με {opponent}', name=name, opponent=nick(names.get(other))),
        _(
          '{round}. Κανονίστε το ματς μόνοι σας και καταγράψτε το όπως πάντα.',
          round=round_text(slot),
        ),
        url,
      )
    title = _('{name}: περνάς χωρίς αγώνα', name=name)
    feed = slams.feeder(rounds, slot, me)
    if feed and feed['a'] is not None and feed['b'] is not None:
      names = slam_store.people([feed['a'], feed['b']])
      return (
        title,
        _(
          '{round}: περιμένεις όποιον περάσει από το {a} - {b}.',
          round=round_text(slot),
          a=nick(names.get(feed['a'])),
          b=nick(names.get(feed['b'])),
        ),
        url,
      )
    return title, _('{round}: περιμένεις αντίπαλο.', round=round_text(slot)), url

  if kind == 'hurry':
    # The run-up to the Finals: whoever still has a match to play.
    mine = [slot for slot in slams.open_slots(rounds) if me in (slot['a'], slot['b'])]
    if slam_db.status != 'playing' or not mine:
      return None  # played since
    title = _('{name}: τα Finals πλησιάζουν', name=name)
    if len(mine) > 1:
      return (
        title,
        _(
          'Σου μένουν {n} αγώνες. Παίξτε τους πριν την 1η Δεκεμβρίου, που ξεκινούν τα Poures Finals.',
          n=len(mine),
        ),
        url,
      )
    other = mine[0]['b'] if mine[0]['a'] == me else mine[0]['a']
    return (
      title,
      _(
        'Σου μένει ο αγώνας με {opponent} ({round}). Παίξτε τον πριν την 1η Δεκεμβρίου, που ξεκινούν τα Poures Finals.',
        opponent=nick(slam_store.people([other]).get(other)),
        round=round_text(mine[0]),
      ),
      url,
    )

  if kind == 'pair':
    slot = next((s for s in slams.all_slots(rounds) if s['key'] == data.get('slot')), None)
    if not slot or slot['state'] not in slams.OPEN_STATES or me not in (slot['a'], slot['b']):
      return None  # played or changed since
    other = slot['b'] if slot['a'] == me else slot['a']
    return (
      _(
        '{name}: επόμενος αντίπαλος {opponent}',
        name=name,
        opponent=nick(slam_store.people([other]).get(other)),
      ),
      _('{round}. Κανονίστε το ματς μόνοι σας.', round=round_text(slot)),
      url,
    )

  if kind == 'walkover':
    out = data.get('out')
    entry = (slam_db.dropouts or {}).get(str(out))
    if not entry:
      return None
    emoji, reason = slam_store.reason(entry.get('reason'))
    title = _(
      '{name}: {opponent} αποσύρθηκε', name=name, opponent=nick(slam_store.people([out]).get(out))
    )
    slot = next((s for s in slams.all_slots(rounds) if s['key'] == data.get('slot')), None)
    if slot and slot['part'] == 'group':
      return (
        title,
        _(
          '{emoji} {reason}. Το ματς σας στο Group μετράει για νίκη σου.',
          emoji=emoji,
          reason=_(reason),
        ),
        url,
      )
    return title, _('{emoji} {reason}. Περνάς χωρίς αγώνα.', emoji=emoji, reason=_(reason)), url

  if kind == 'champion':
    champion_id = slam_db.champion_key.id() if slam_db.champion_key else None
    if slam_db.status != 'finished' or champion_id is None or champion_id != data.get('champion'):
      return None
    runner_up_id = slam_db.runner_up_key.id() if slam_db.runner_up_key else None
    names = slam_store.people([champion_id, runner_up_id])
    last = slams.final(rounds)
    if me == champion_id:
      title = _('Πήρες το {name}!', name=name)
    else:
      title = _('{champion} πήρε το {name}!', champion=nick(names.get(champion_id)), name=name)
    if last['state'] == slams.DONE:
      sets = sorted([last['sets_a'], last['sets_b']], reverse=True)
      body = _(
        'Final: {champion} {a}-{b} {runner_up}.',
        champion=nick(names.get(champion_id)),
        a=sets[0],
        b=sets[1],
        runner_up=nick(names.get(runner_up_id)),
      )
    else:
      body = _('Συγχαρητήρια!')
    return title, body, url

  if kind == 'settle':
    if data.get('champion') is not None and (
      not slam_db.champion_key or slam_db.champion_key.id() != data['champion']
    ):
      return None  # the final was changed since
    rows = slam_store.payments(slam_db)
    owe = [row for row in rows if row['payer'] == me and row['state'] == 'due']
    get = [row for row in rows if row['receiver'] == me and row['state'] != 'settled']
    names = slam_store.people([row['receiver'] for row in owe] + [row['payer'] for row in get])
    url += '#settle'
    if len(owe) == 1:
      return (
        _(
          '{name}: {receiver} περιμένει {amount} € από σένα',
          name=name,
          receiver=nick(names.get(owe[0]['receiver'])),
          amount=owe[0]['amount'],
        ),
        _('Πάτα «Πλήρωσα» στη σελίδα του Slam όταν τα δώσεις.'),
        url,
      )
    if owe:
      return (
        _(
          '{name}: χρωστάς {a} € ({first}) και {b} € ({second})',
          name=name,
          a=owe[0]['amount'],
          first=nick(names.get(owe[0]['receiver'])),
          b=owe[1]['amount'],
          second=nick(names.get(owe[1]['receiver'])),
        ),
        _('Πάτα «Πλήρωσα» στη σελίδα του Slam όταν τα δώσεις.'),
        url,
      )
    if get:
      return (
        _('{name}: παίρνεις {amount} €', name=name, amount=sum(row['amount'] for row in get)),
        _(
          'Από: {names}. Πάτα «Τα πήρα» όταν πληρωθείς.',
          names=', '.join(nick(names.get(row['payer'])) for row in get),
        ),
        url,
      )
    return None

  if kind == 'paid':
    row = next(
      (
        r
        for r in slam_store.payments(slam_db)
        if r['payer'] == data.get('payer') and r['receiver'] == me
      ),
      None,
    )
    if not row or row['state'] != 'paid':
      return None
    payer_db = slam_store.people([row['payer']]).get(row['payer'])
    return (
      _('{payer} λέει ότι σου έδωσε {amount} €', payer=nick(payer_db), amount=row['amount']),
      _('Πάτα «Τα πήρα» στη σελίδα του Slam για να κλείσει.'),
      url + '#settle',
    )

  return None
