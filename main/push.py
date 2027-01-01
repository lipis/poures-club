"""Phone notifications (Web Push) for bets, matches and club meetings.

A member turns them on with one tap on the bell in the header or on
/profile/ (control/notify.py); each
phone or computer is a model.PushSubscription. Android and computers get them
in the browser; an iPhone gets them once the site is on its Home Screen
(iOS 16.4 and later). No app store and no outside service: the browsers'
own push services carry them, signed with the club's VAPID key pair, which is
made on the first use and kept in the Config."""

import base64
from datetime import datetime
from datetime import timedelta
import contextlib
import hashlib
import json
import logging

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb
import requests

import bet_guests
import bet_places
import bets
import captains
import clubs
import config
import former
import garmin_club
import i18n
import model
import pacts
import tv_guide
import watches

TTL = 24 * 3600  # a notification nobody got within a day is stale
GUS_TTL = 5 * 60  # and the hand against Gus is over long before that


def ttl_until(until, now=None):
  """The seconds a notification is worth keeping for a phone that can't take
  it yet (off, no signal, saving battery): until then, at most a day. The
  push service drops it after that, instead of showing it late."""
  left = (until - (now or datetime.utcnow())).total_seconds()
  return max(0, min(TTL, int(left)))


def _b64(data):
  return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def make_keys():
  """(public, private) VAPID keys, base64url: the raw P-256 point and number."""
  from cryptography.hazmat.primitives import serialization
  from cryptography.hazmat.primitives.asymmetric import ec

  private = ec.generate_private_key(ec.SECP256R1())
  public = private.public_key().public_bytes(
    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
  )
  return _b64(public), _b64(private.private_numbers().private_value.to_bytes(32, 'big'))


def public_key():
  """The key the browsers need to subscribe. Made and saved on the first call."""
  config_db = config.CONFIG_DB
  if not config_db.push_public_key or not config_db.push_private_key:
    config_db.push_public_key, config_db.push_private_key = make_keys()
    config_db.put()
  return config_db.push_public_key


def subscription_id(endpoint):
  return hashlib.sha256(endpoint.encode()).hexdigest()


def read(data):
  """What to save of a browser's PushSubscription JSON. None if it's bad."""
  try:
    endpoint = data['endpoint']
    p256dh, auth = data['keys']['p256dh'], data['keys']['auth']
  except KeyError, TypeError:
    return None
  parts = [endpoint, p256dh, auth]
  if not all(isinstance(part, str) and len(part) <= 1000 for part in parts):
    return None
  if not endpoint.startswith('https://'):
    return None
  return {'id': subscription_id(endpoint), 'endpoint': endpoint, 'p256dh': p256dh, 'auth': auth}


def subscribe(user_db, data):
  """Saves it for user_db. None if it's bad."""
  device = read(data)
  if not device:
    return None
  sub_db = model.PushSubscription(user_key=user_db.key, **device)
  sub_db.put()
  return sub_db


def unsubscribe(user_db, endpoint):
  sub_db = model.PushSubscription.get_by_id(subscription_id(endpoint or ''))
  if sub_db and sub_db.user_key == user_db.key:
    sub_db.key.delete()


def rings_for(endpoint):
  """What a device rings for: 'club', 'family' (family_phones.py), 'tv' (tv_follows.py) and
  'support' (support.py). Each has a model of its own, so that turning one on turns on nothing
  else. The browser holds on to the device while there is one of them."""
  kinds = {
    'club': model.PushSubscription,
    'family': model.FamilyDevice,
    'tv': model.TvFollower,
    'support': model.SupportDevice,
  }
  phone = subscription_id(endpoint or '')
  found = ndb.get_multi([ndb.Key(kind, phone) for kind in kinds.values()])
  return {name for name, db in zip(kinds, found) if db}


def is_for_others(user_db, data):
  """Whether somebody has turned a device on for something else, and not for their clubs. data:
  its subscription."""
  device = read(data)
  if not device or not rings_for(device['endpoint']) - {'club'}:
    return False
  sub_db = model.PushSubscription.get_by_id(device['id'])
  return not sub_db or sub_db.user_key != user_db.key


def has_devices(user_db):
  return bool(
    user_db
    and model.PushSubscription.query(model.PushSubscription.user_key == user_db.key).get(
      keys_only=True
    )
  )


def on_keys():
  """The keys of everybody with a device on."""
  return {
    s.user_key
    for s in model.PushSubscription.query().fetch(projection=[model.PushSubscription.user_key])
  }


def reachable():
  """The active members with a device on, by name."""
  user_dbs = [db for db in ndb.get_multi(list(on_keys())) if db and db.active and not db.outsider]
  return sorted(user_dbs, key=lambda db: (db.nickname or db.name).lower())


def send(
  user_db,
  title,
  body='',
  url='/',
  tag='',
  ttl=TTL,
  again=False,
  session=None,
  but=(),
  by=None,
):
  """Sends to every device of user_db. True if at least one took it: the push
  service, that is, which keeps it for ttl seconds until the phone does. A newer
  notification takes the place of the one with the same tag without a sound;
  with again the phone rings for it too. session: see send_all(). but: the ids of the
  devices that have heard it from somewhere else. by: the key of whoever is behind it, for
  what one member says or sends to another."""
  if not user_db or not user_db.active or is_held(user_db, by):
    return False
  sub_dbs = [db for db in model.PushSubscription.of(user_db.key) if db.key.id() not in but]
  return deliver(sub_dbs, user_db.key.id(), title, body, url, tag, ttl, again, session)


def is_held(user_db, by):
  """Nothing rings between two members while the word is out between them (pacts.py)."""
  return bool(by) and pacts.is_quiet(by.id(), user_db.key.id())


def deliver(sub_dbs, who, title, body='', url='/', tag='', ttl=TTL, again=False, session=None):
  """The same to these devices, whoever they are of (who, for the log). Those the
  push service says are gone (404/410) are deleted."""
  if not sub_dbs:
    return False
  from pywebpush import WebPushException
  from pywebpush import webpush

  payload = json.dumps({'title': title, 'body': body, 'url': url, 'tag': tag, 'again': again})
  public_key()  # makes the keys if this is the very first notification
  delivered = False
  for sub_db in sub_dbs:
    try:
      webpush(
        {'endpoint': sub_db.endpoint, 'keys': {'p256dh': sub_db.p256dh, 'auth': sub_db.auth}},
        payload,
        vapid_private_key=config.CONFIG_DB.push_private_key,
        vapid_claims={'sub': config.CANONICAL_ROOT},
        ttl=ttl,
        headers={'Urgency': 'high'},
        timeout=10,
        requests_session=session,
      )
      delivered = True
      logging.info('push.sent user=%s tag=%s', who, tag)
    except WebPushException as error:
      status = error.response.status_code if error.response is not None else None
      if status in (404, 410):
        sub_db.key.delete()
        logging.info('push.gone user=%s status=%s', who, status)
      else:
        logging.warning('push.failed user=%s status=%s error=%r', who, status, error)
    except Exception as error:  # a push service that's down mustn't stop the rest
      logging.warning('push.failed user=%s error=%r', who, error)
  return delivered


def send_all(user_dbs, write, by=None):
  """A message somebody is waiting to see sent, to several members. write()
  gives its (title, body, url) in the language of each. by: as in send(). They share one
  connection: opening a new one for every device costs a small instance more
  than the rest of the work. Returns (those it reached, those it didn't)."""
  heard, missed = [], []
  with requests.Session() as session:
    for user_db in user_dbs:
      with in_lang(user_db):
        title, body, url = write()
      # No tag: a second message shows next to the first, not over it.
      took = send(user_db, title, body, url, session=session, by=by)
      (heard if took else missed).append(user_db)
  return heard, missed


@contextlib.contextmanager
def in_lang(user_db):
  """Texts and URLs for user_db, or whatever has a `lang`, in their language, outside a
  request too."""
  from main import app

  with app.app_context(), app.test_request_context('/', base_url=config.CANONICAL_ROOT):
    flask.g.lang = user_db.lang if user_db.lang in i18n.LANGUAGES else i18n.DEFAULT
    yield


###############################################################################
# What gets sent
###############################################################################
def bet(bet_db, user_db, other_db, news):
  """What happened to a bet with other_db. news is new (they offered it), counter, yes,
  chicken, set (somebody has to set it) or on."""
  _ = i18n.gettext
  name = other_db.nickname or other_db.name
  with in_lang(user_db):
    title, body = {
      'new': (
        _('{name} σου βάζει στοίχημα', name=name),
        _('Δέχεσαι, κάνεις αντιπρόταση ή είσαι Κότα;'),
      ),
      'counter': (
        _('{name} κάνει αντιπρόταση στο στοίχημα', name=name),
        _('Δέχεσαι, κάνεις αντιπρόταση ή είσαι Κότα;'),
      ),
      'yes': (
        _('{name} δέχτηκε το στοίχημα', name=name),
        _('Τώρα το βάζει ο αρχηγός του τένις ή ένας admin.'),
      ),
      'chicken': (
        _('🐔 {name}: Κότα!', name=name),
        _('Δεν δέχτηκε το στοίχημα. Θα φαίνεται για μια εβδομάδα.'),
      ),
      'set': (
        _('Ένα στοίχημα σε περιμένει'),
        _('Συμφώνησαν. Το βάζεις;'),
      ),
      'on': (
        _('Το στοίχημα με τον παίχτη {name} ισχύει', name=name),
        _('Από τώρα μετράνε τα σετ. Τα λέμε στο γήπεδο!'),
      ),
    }[news]
    url = flask.url_for('bet_view', bet_id=bet_db.key.id())
  # Whoever has to set it hears of it in any case.
  by = other_db.key if news != 'set' else None
  return send(user_db, title, body, url, tag='bet-%s' % bet_db.key.id(), by=by)


def _bet_page(shown):
  """(the address of a bet, the tag of its notifications)."""
  if not shown.db:
    return flask.url_for('bet_page'), 'bet-0'
  bet_id = shown.db.key.id()
  return flask.url_for('bet_view', bet_id=bet_id), 'bet-%s' % bet_id


def bet_settled(shown, user_db):
  """To both, once a match has settled it (bets.One). From here on the club takes care of the
  dinner, and all that it asks is on the page."""
  _ = i18n.gettext
  winner_db = shown.players[shown.now['winner']]
  with in_lang(user_db):
    if user_db.key == winner_db.key:
      title, body = _('Κέρδισες το στοίχημα!'), _('Το δείπνο το κερνάς εσύ.')
    else:
      title = _('Το στοίχημα το κέρδισε ο παίχτης {name}', name=winner_db.nickname)
      body = _('Το δείπνο είναι κερασμένο, το φιλοδώρημα δικό σου.')
    body += ' ' + _('Πες μου τι πίνεις, και τα υπόλοιπα είναι δικά μου.')
    url, tag = _bet_page(shown)
  return send(user_db, title, body, '%s#dinner' % url, tag=tag)


def _where(shown):
  """At which restaurant, and when if they know."""
  where = i18n.gettext(bet_places.PLACES[shown.place].name)
  return '%s, %s' % (bets.when_text(shown), where) if bets.phase(shown) == bets.SET else where


def _dinner(shown, user_db, title, body, tag, anchor='dinner'):
  """What has to do with the table is worth hearing until the dinner starts."""
  url, _tag = _bet_page(shown)
  ttl = ttl_until(shown.at) if bets.phase(shown) == bets.SET else TTL
  return send(user_db, title, body, '%s#%s' % (url, anchor), tag=tag, ttl=ttl, again=True)


def dinner_time(shown, user_db):
  """To whoever is at the table: when it is."""
  with in_lang(user_db):
    return _dinner(shown, user_db, i18n.gettext('Ώρα για δείπνο'), _where(shown), _when(shown))


def _when(shown):
  """The tag of the notifications about the time: the last one takes the place of the rest."""
  return 'dinner-%s' % bets.ref_of(shown.db)


def dinner_open(shown, user_db):
  """To every other member: they may come too."""
  _ = i18n.gettext
  first_db, second_db = shown.players
  with in_lang(user_db):
    title = _('Δείπνο με {name1} και {name2}', name1=first_db.nickname, name2=second_db.nickname)
    body = '%s. %s' % (_where(shown), _('Έλα κι εσύ, πληρώνεις το δικό σου.'))
    return _dinner(shown, user_db, title, body, _when(shown))


def dinner_today(shown, user_db):
  """On the morning of the day, and to whoever hasn't answered yet. With one question at most:
  whether they come, whether the two have booked a table, or the one of the paparazzi."""
  _ = i18n.gettext
  who = bets.id_of(user_db)
  with in_lang(user_db):
    title, body = _('Σήμερα έχουμε δείπνο!'), _where(shown)
    if bets.stand(shown, who) == bet_guests.INVITED:
      title, body = _('Σε καλούν για δείπνο!'), '%s. %s' % (body, _('Πες μου μόνο τι πίνεις.'))
    elif bets.runs_dinner(shown, user_db) and not bets.booking(shown):
      body += '. ' + _('Κλείσατε τραπέζι;')
    elif bets.press_waits(shown, who):
      body += '. ' + bets.press_asks(shown, who)
    return _dinner(shown, user_db, title, body, _when(shown))


def dinner_starts(shown, user_db):
  """To the two, when it does: a tap opens the code for the waiter. The paparazzi are under
  it, for whoever hasn't answered them."""
  _ = i18n.gettext
  who = bets.id_of(user_db)
  with in_lang(user_db):
    title, body = (
      _('Καλή όρεξη!'),
      _('Η παραγγελία είναι έτοιμη. Δείξτε αυτό το QR στον σερβιτόρο.'),
    )
    if bets.press_waits(shown, who):
      body += ' ' + bets.press_asks(shown, who)
    return _dinner(shown, user_db, title, body, _when(shown), anchor='bet-order')


def dinner_guest(shown, user_db, guest):
  """Where a guest is now (bet_guests.py), to them or to the two."""
  _ = i18n.gettext
  name = bets.name_of(shown, guest.id)
  with in_lang(user_db):
    body = _where(shown)
    if guest.said == bet_guests.INVITED:
      title, body = _('Σε καλούν για δείπνο!'), '%s. %s' % (body, _('Πες μου μόνο τι πίνεις.'))
    elif guest.said == bet_guests.ASKED:
      title, body = _('{name} θέλει να έρθει στο δείπνο', name=name), _('Λες ναι ή όχι;')
    elif guest.said == bet_guests.NO:
      title = _('Δεν χωράει άλλος στο δείπνο αυτή τη φορά.')
    elif guest.said == bet_guests.CANT:
      title = _('{name} δεν μπορεί να έρθει στο δείπνο', name=name)
    elif guest.user and guest.user.key == user_db.key:
      title = _('Είσαι στο τραπέζι!')
    else:
      title = _('{name} έρχεται στο δείπνο', name=name)
    return _dinner(shown, user_db, title, body, 'guest-%s-%s' % (bets.ref_of(shown.db), guest.id))


def _bill_tag(shown):
  return 'bill-%s' % bets.ref_of(shown.db)


def _puts(shown, user_db, *more):
  """What they put, and who pays the waiter with it, as the receipt says it."""
  _ = i18n.gettext
  who = bets.id_of(user_db)
  cents = bets.puts(shown, who)
  puts = (
    _('Βάζεις {euros}.', euros=i18n.format_euros(cents)) if cents else _('Εσύ δεν βάζεις τίποτα!')
  )
  return ' '.join(text for text in (puts, *more, bets.settles(shown, who)) if text)


def dinner_bill(shown, user_db):
  """To everybody at the table once the bill is in. What the others put is on the page."""
  _ = i18n.gettext
  with in_lang(user_db):
    title = _('Ο λογαριασμός: {euros}', euros=i18n.format_euros(shown.table.bill))
    tip = _('Το φιλοδώρημα είναι δικό σου: 10, 20 ή 30%, εσύ διαλέγεις.')
    body = _puts(shown, user_db, tip if user_db.key == bets.loser(shown).key else '')
    return _dinner(shown, user_db, title, body, _bill_tag(shown))


def dinner_treat(shown, user_db):
  """To the same, in the place of that: somebody takes all of it."""
  _ = i18n.gettext
  with in_lang(user_db):
    title = _('{name} κερνάει όλο το τραπέζι!', name=bets.name_of(shown, bets.treat_of(shown)))
    return _dinner(shown, user_db, title, _puts(shown, user_db), _bill_tag(shown))


def dinner(shown, user_db):
  """The picture of the dinner is in, the last thing of a bet (bets.One)."""
  _ = i18n.gettext
  first_db, second_db = shown.players
  with in_lang(user_db):
    title = '📸 %s' % _('Η φωτογραφία από το δείπνο')
    body = '%s %d–%d %s' % (first_db.nickname, *shown.now['sets'], second_db.nickname)
    url, tag = _bet_page(shown)
  return send(user_db, title, body, url, tag=tag)


def _slip_page(shown):
  """(the address of a slip, the tag of its notifications)."""
  tag = 'slip-%s' % shown.db.key.id()
  return '%s#%s' % (flask.url_for('stoixismash'), tag), tag


def slip_signed(shown, text):
  """One on a match that doesn't count says so before anything else."""
  return '%s: %s' % (shown.sign, text) if shown.sign else text


def _slip_match(shown):
  """The match that the money is on, as 'Alice – Bob', or 'Alice 2–1 Bob' once it's over."""
  first_db, second_db = shown.players
  score = ' %d–%d ' % tuple(shown.score) if shown.score else ' – '
  return first_db.nickname + score + second_db.nickname


def slip_offer(shown):
  """What each of the two puts in and what there is to win, for whoever was asked."""
  _ = i18n.gettext
  return _(
    '{n} € ότι κερδίζει {pick}. Εσύ {m} € με {other}, κι ο νικητής παίρνει {pot} €.',
    n=shown.euros[0],
    m=shown.euros[1],
    pick=shown.players[0].nickname,
    other=shown.players[1].nickname,
    pot=shown.pot,
  )


def slip_asked(shown):
  """To whoever has to say yes or no."""
  _ = i18n.gettext
  with in_lang(shown.friend):
    title = _('{name} σε προκαλεί στο Stoixismash', name=shown.starter.nickname)
    body = slip_offer(shown)
    url, tag = _slip_page(shown)
  title = slip_signed(shown, title)
  return send(shown.friend, title, body, url, tag=tag, by=shown.starter.key)


def slip_answered(shown):
  """To whoever started it: the yes, or the no."""
  _ = i18n.gettext
  name = shown.friend.nickname
  with in_lang(shown.starter):
    if shown.stage == 'no':
      title = _('{name}: Πάσο', name=name)
      body = _('{match}. Ρώτα κάποιον άλλον.', match=_slip_match(shown))
    else:
      title = _('{name}: Μέσα!', name=name)
      body = _('{match}. Παίζεται για {n} €.', match=_slip_match(shown), n=shown.pot)
    url, tag = _slip_page(shown)
  title = slip_signed(shown, title)
  return send(shown.starter, title, body, url, tag=tag, by=shown.friend.key)


def slip_settled(shown, user_db):
  """To both of them, how it went."""
  _ = i18n.gettext
  other_db = next(person for person in shown.people if person.key != user_db.key)
  with in_lang(user_db):
    body = _slip_match(shown)
    if shown.stage == 'void':
      title = _('Το κουπόνι με {name} δεν μετράει', name=other_db.nickname)
      body = '%s. %s' % (body, _('Ήταν ήδη στο γήπεδο'))
    elif shown.stage == 'even':
      title = _('Ισοπαλία: ο καθένας τα δικά του')
    elif shown.people[shown.winner].key == user_db.key:
      title = _('Τα παίρνεις όλα, {n} €!', n=shown.pot)
      body = _('{score}. Έκπληξη!', score=body) if shown.is_surprise else body
    else:
      title = _('{name} τα παίρνει όλα, {n} €', name=other_db.nickname, n=shown.pot)
    url, tag = _slip_page(shown)
  return send(user_db, slip_signed(shown, title), body, url, tag=tag)


def smash_signed(user_db, owner_db):
  """To the owner of Stoixismash, or to the admins while it has none: somebody waits for a yes."""
  _ = i18n.gettext
  name, tag = user_db.nickname or user_db.name, 'smash-%d' % user_db.key.id()
  if not owner_db:
    text = 'Signed the contract, and waits for a yes.'
    return to_admins('Stoixismash: %s' % name, text, '/stoixismash/office/', tag)
  with in_lang(owner_db):
    title = _('{name} θέλει να μπει στο ρόστερ', name=name)
    body = _('Υπέγραψε το συμβόλαιο. Λείπει μόνο η δική σου υπογραφή.')
    url = flask.url_for('smash_office')
  return send(owner_db, title, body, url, tag=tag)


def smash_agreed(user_db):
  """To whoever the owner said yes to."""
  _ = i18n.gettext
  with in_lang(user_db):
    title = _('Είσαι στο ρόστερ της Stoixismash')
    body = _('Το συμβόλαιο έχει και τις δύο υπογραφές. Σε περιμένουν {n} μάρκες.', n=900)
    url = flask.url_for('stoixismash')
  return send(user_db, title, body, url, tag='smash')


def new_captain_text(club_key, by_db):
  """(title, body) for the member who was just made a club's captain, in the
  current language (branch_talk.py)."""
  _ = i18n.gettext
  name = next(name for key, _icon, name in clubs.CLUBS if key == club_key)
  body = _(
    'Το club ήρθε σε σένα από: {name}. Από εδώ και πέρα εσύ αποφασίζεις ποιος μπαίνει.',
    name=signed(by_db, club_key),
  )
  return _('Είσαι {new}: {club}', club=_(name), **captains.words(club_key)), body


def summit_star(user_db):
  """They are the guest star of the vote for the next summit (control/summit_vote.py)."""
  with in_lang(user_db):
    title = i18n.gettext('Πού πάμε;')
    body = i18n.gettext('Ψήφισε! Είσαι ο guest star και το όχι σου είναι βέτο.')
    url = flask.url_for('summit_vote')
  return send(user_db, title, body, url, tag='summit-star')


def summit_in(user_db):
  """Somebody let them in where the summits are (summit_crew.py)."""
  with in_lang(user_db):
    title = i18n.gettext('Κάτι άνοιξε για σένα')
    body = i18n.gettext('Έλα να δεις. Και μην το πεις πουθενά.')
    url = flask.url_for('summit_list')
  return send(user_db, title, body, url, tag='summit-in')


def summit_vote_waits(user_db):
  """They haven't voted yet for where or when the next one is."""
  with in_lang(user_db):
    title = i18n.gettext('Πού πάμε;')
    body = i18n.gettext('Λείπει ακόμα η ψήφος σου.')
    url = flask.url_for('summit_vote')
  return send(user_db, title, body, url, tag='summit-vote')


def summit_asks(user_db, summit_id):
  """They haven't said whether they come to the next one."""
  with in_lang(user_db):
    title = i18n.gettext('Έρχεσαι;')
    body = i18n.gettext('Πες ναι ή όχι με ένα πάτημα, για να ξέρουμε πόσοι είμαστε.')
    url = flask.url_for('summit_view', ref=summit_id)
  return send(user_db, title, body, url, tag='summit-ask')


def summit_days_wait(user_db, summit_id):
  """They haven't said when they can (control/summit_days.py)."""
  with in_lang(user_db):
    title = i18n.gettext('Πότε μπορείς;')
    body = i18n.gettext('Λείπει ακόμα η ψήφος σου.')
    url = flask.url_for('summit_view', ref=summit_id)
  return send(user_db, title, body, url, tag='summit-ask')


def signed(by_db, club_key=None):
  """Whoever did something in a club, in the language of the moment. A founder who isn't its
  captain always signs as one, so that nobody wonders what they have to do with it (Lipis,
  2026-12-30: "We always sign with the founder")."""
  name = by_db.nickname or by_db.name
  if by_db.founder and club_key not in by_db.owns:
    return i18n.gettext('{name}, ιδρυτής', name=name)
  return name


def club_signature(club_key, by_db):
  """What a message to a club says on top, in the language of the moment: the
  title of its captain, or the name of a founder or an admin who isn't."""
  _ = i18n.gettext
  club = _(next(name for key, _icon, name in clubs.CLUBS if key == club_key))
  if club_key in by_db.owns:
    return _('{The} {title} · {club}', club=club, **captains.words(club_key))
  return '%s · %s' % (signed(by_db, club_key), club)


JOINED_DELAY = 2 * 60  # time to take back a club tapped by a slip (invites.py)
JOINED_QUIET = 24 * 3600  # in and out and in again is one piece of news


def queue_garmin(user_db, before):
  """A member put in a Garmin that isn't in the last pull (before: what they
  had): the admins hear it's time for one, after JOINED_DELAY for typos."""
  if user_db.watch != watches.GARMIN:
    return
  if user_db.garmin != before and garmin_club.missing(user_db.garmin) == 'pull':
    deferred.defer(garmin_added, user_db.key, user_db.garmin, _countdown=JOINED_DELAY)


def garmin_added(user_key, garmin_id):
  if not config.CONFIG_DB_LOADED:
    config.load_config_db()
  user_db = user_key.get()
  if not user_db or not user_db.active or user_db.garmin != garmin_id:
    return 0
  if user_db.watch != watches.GARMIN:
    return 0
  if not memcache.add('garmin-%s-%s' % (user_key.id(), garmin_id.lower()), 1, time=JOINED_QUIET):
    return 0
  return tell_admins_to_pull(user_db, '%s added their Garmin')


def tell_admins_to_pull(user_db, title):
  with in_lang(user_db):  # a deferred task has no page of its own for url_for
    url = flask.url_for('user_update', user_id=user_db.key.id())
  return to_admins(
    title % (user_db.nickname or user_db.name),
    'Pull Garmin to get their public records: %s' % user_db.garmin,
    url,
    tag='garmin-%s' % user_db.key.id(),
    skip=user_db.key.id(),
  )


def garmin_opened(user_key):
  """They say what was hidden is public now: Garmin doesn't tell us."""
  if not config.CONFIG_DB_LOADED:
    config.load_config_db()
  user_db = user_key.get()
  if not user_db or not user_db.active or not user_db.garmin:
    return 0
  return tell_admins_to_pull(user_db, '%s made their Garmin public')


def match_logged(match_db, logger_db, user_db, opponent_db):
  """The opponent of whoever logged the match: the score and their Elo."""
  _ = i18n.gettext
  mine = user_db.key == match_db.player1_key
  my_sets = match_db.player1_sets if mine else match_db.player2_sets
  their_sets = match_db.player2_sets if mine else match_db.player1_sets
  elo_diff = match_db.elo1_diff if mine else match_db.elo2_diff
  with in_lang(user_db):
    title = _(
      '{logger} κατέγραψε τον αγώνα σας',
      logger=logger_db.nickname if logger_db else config.BRAND_NAME,
    )
    body = '%s %s-%s %s' % (user_db.nickname, my_sets, their_sets, opponent_db.nickname)
    if elo_diff:
      body += ' · Elo %s%s' % ('+' if elo_diff >= 0 else '', i18n.format_number(round(elo_diff, 1)))
    url = flask.url_for('match_view', match_id=match_db.key.id())
  by = logger_db.key if logger_db else None
  return send(user_db, title, body, url, tag='match-%s' % match_db.key.id(), by=by)


def photos_missing(today=None):
  """Once a day, after lunch (cron.yaml): whoever played in a match that was logged
  yesterday and has added no photo hears about it, in one notification for all their
  matches (match_photos.py). Returns how many heard."""
  import match_photos
  import slam_store

  if not config.CONFIG_DB.has_google:
    return 0
  _ = i18n.gettext
  today = today or slam_store.today()
  sent = 0
  for player_key, match_dbs in match_photos.forgotten(today).items():
    user_db = player_key.get()
    # The job may run again.
    if not user_db or not memcache.add('photo-%s-%s' % (player_key.id(), today), 1, time=TTL):
      continue
    with in_lang(user_db):
      matches = ', '.join(
        '%s %s-%s %s'
        % (
          former.member(match_db.player1_key).nickname,
          match_db.player1_sets,
          match_db.player2_sets,
          former.member(match_db.player2_key).nickname,
        )
        for match_db in match_dbs
      )
      title = '📸 %s' % _('Λείπει η φωτογραφία σου')
      body = _('{matches}. Αν έχεις μία, βάλ’ τη στον αγώνα.', matches=matches)
      url = flask.url_for('match_view', match_id=match_dbs[0].key.id()) + '#photo'
    sent += bool(send(user_db, title, body, url, tag='match-photo'))
  return sent


###############################################################################
# Every club match, to everyone with notifications on (one switch, Lipis)
###############################################################################
def queue_club_match(match_db):
  """A new match: after club_notify.MATCH_DELAY (typo fixes, Elo of the day),
  every active member with a device on hears about it, except its players
  (they get their own one from club_notify.match_logged). Whoever is in a team from
  outside hears only about their own player."""
  import club_notify

  deferred.defer(club_match, match_db.key, _countdown=club_notify.MATCH_DELAY)


def fans_of(player_keys, but=()):
  """Who hears about a match of these two, besides them: every active member with a
  device on, and whoever is in the team of one of them from outside. but: the keys of
  whoever knows."""
  import teams

  keys = on_keys() - {*player_keys, *but}
  fans = [user_db for user_db in ndb.get_multi(list(keys)) if user_db and user_db.active]
  if any(user_db.outsider for user_db in fans):
    theirs = teams.keys_of(player_keys)
    fans = [user_db for user_db in fans if not user_db.outsider or user_db.key in theirs]
  return fans


def club_match(match_key):
  import club_notify

  club_notify.ensure_config()
  _ = i18n.gettext
  match_db = match_key.get()
  if not match_db or match_db.is_on:
    return
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  if not player1_db or not player2_db:
    return
  # The winner first.
  winner_first = match_db.player1_sets >= match_db.player2_sets
  a, b = (player1_db, player2_db) if winner_first else (player2_db, player1_db)
  sets_a, sets_b = sorted([match_db.player1_sets, match_db.player2_sets], reverse=True)
  diff = (match_db.elo1_diff if winner_first else match_db.elo2_diff) or 0

  def says():
    title = '%s %s-%s %s' % (a.nickname, sets_a, sets_b, b.nickname)
    body = i18n.format_date(match_db.date, 'short')
    if diff:
      body += ' · %s Elo %s%s' % (
        a.nickname,
        '+' if diff >= 0 else '',
        i18n.format_number(round(diff, 1)),
      )
    return title, body, flask.url_for('match_view', match_id=match_db.key.id())

  tell_the_end([a.key, b.key], match_db.live_key, says, 'club-match-%s' % match_db.key.id())


def tell_the_end(player_keys, live_key, says, tag):
  """How a match of these two went, to everybody who hears that: the members, and the fans of the
  tennis. But not on a phone that has heard it while it was live, as live_key."""
  import tv_follows

  fans, heard = fans_of(player_keys), tv_follows.who_heard_the_end(live_key)
  for user_db in fans:
    with in_lang(user_db):
      title, body, url = says()
    send(user_db, title, body, url, tag=tag, but=heard)
  tv_follows.tell_the_result(live_key, says, tag, {user_db.key for user_db in fans})


def tell_of_live(live_key, find, text, url, again=False):
  """The members that find(live_db) names hear something about a live match that isn't
  over: text(live_db, names) in their language, a title and what goes under it, and
  url(ref) opens. again: their phone rings even with the one before it still there. Returns
  those whose phone took it."""
  import club_notify

  club_notify.ensure_config()
  live_db = live_key.get()
  if not live_db or not live_db.is_open:
    return []
  player_dbs = former.there(live_db.player_keys)
  if not all(player_dbs):
    return []
  heard = []
  for user_db in ndb.get_multi(find(live_db)):
    if not user_db or not user_db.active:
      continue
    with in_lang(user_db):
      title, body = text(live_db, ' – '.join(player_db.nickname for player_db in player_dbs))
      where = url(live_db.ref)
    tag = 'live-chair-%s' % live_db.ref
    if send(user_db, title, body, where, tag=tag, ttl=1800, again=again):
      heard.append(user_db)
  return heard


def live_opened(live_key):
  """Somebody else keeps the score of their match: one of the two can make them the
  umpire with one tap (live_store.appoint())."""

  def text(live_db, names):
    opener_db = live_db.user_key.get()
    return 'LIVE: ' + names, i18n.gettext(
      '{name} κρατάει το σκορ του αγώνα σας. Να γίνει διαιτητής;',
      name=opener_db.nickname if opener_db else '',
    )

  tell_of_live(
    live_key,
    lambda live_db: live_db.player_keys,
    text,
    lambda ref: flask.url_for('live_chair', ref=ref),
  )


def live_umpire(live_key):
  """Somebody has put them in the umpire's chair, and there is nothing to accept: it is
  theirs."""

  def text(_live_db, names):
    return i18n.gettext('Τώρα είσαι διαιτητής'), i18n.gettext(
      '{names}. Το σκορ το κρατάς εσύ, πάτα εδώ.', names=names
    )

  tell_of_live(
    live_key,
    lambda live_db: [live_db.umpire_key] if live_db.umpire_key else [],
    text,
    lambda ref: flask.url_for('live_chair', ref=ref),
    again=True,
  )


def live_silent(live_key):
  """Nobody has counted for a while (live_store.call_counter()): the umpire, or whoever counts
  for the two, comes back to the box for the score by hand."""
  import live_store

  def text(_live_db, names):
    return i18n.gettext('Πόσο είναι το σκορ;'), i18n.gettext(
      '{names}. Η κερκίδα άρχισε τα παλαμάκια.', names=names
    )

  def find(live_db):
    key = live_db.umpire_key if live_db.has_umpire else live_store.counter_key(live_db)
    return [key] if key else []

  tell_of_live(
    live_key,
    find,
    text,
    lambda ref: flask.url_for('live_chair', ref=ref) + '#pad-fix',
    again=True,
  )


def live_closed(live_key):
  """Everybody forgot about it, and it has closed by itself (live_store.close_if_quiet()).
  Whoever is in it hears where it stopped: the first tap on the score puts it on again.
  Returns those whose phone took it."""
  import live_store

  def text_for(question):
    def text(live_db, names):
      return i18n.gettext(question), i18n.gettext(
        '{names}: {score}. Έκλεισε μόνος του, πάτα εδώ και συνεχίζει.',
        names=names,
        score=live_store.score_of(live_db).text(),
      )

    return text

  def others(live_db):
    keys = dict.fromkeys(filter(None, (live_db.umpire_key, live_db.user_key)))
    return [key for key in keys if key not in live_db.player_keys]

  heard = []
  for find, question in (
    (lambda live_db: live_db.player_keys, 'Παίζετε ακόμα;'),
    (others, 'Παίζουν ακόμα;'),
  ):
    heard += tell_of_live(
      live_key,
      find,
      text_for(question),
      lambda ref: flask.url_for('live_chair', ref=ref),
      again=True,
    )
  return heard


def live_match(live_key):
  """A match is being played right now, or its last set starts (live_store.tell_if_on()):
  everybody who hears how it ends (club_match) can go and watch it, and so can whoever follows it
  on Poures TV (tv_follows.py). Those who are in it know, and so does whoever is watching. On a
  demo the two on the court are the last ones to know, and whoever started it hears it wherever
  they are."""
  import live_score
  import live_store
  import tv_follows

  live_db, score, player_dbs = _live_now(live_key)
  if not live_db or live_db.status != 'on':
    return
  here = live_store.here(live_db)
  if live_db.demo:
    fans = fans_of((), but=(live_db.user_key,))
  else:
    fans = fans_of(live_db.player_keys, but=(live_db.user_key, live_db.umpire_key))
  fans = [user_db for user_db in fans if 'u%d' % user_db.key.id() not in here]
  if live_db.demo:
    fans += _starter_of(live_db)
  sets = [numbers for numbers, _one, _side in live_score.shown_sets(score)] + [score.games]
  is_last = score.winner is None and score.sets_won == [score.to_win - 1] * 2
  if is_last and not any(score.games):
    sets.pop()

  def says(of_idol=False):
    title = _live_title(live_db, player_dbs)
    come = 'Παίζει το ίνδαλμά σου' if of_idol else 'Μπες στην κερκίδα'
    body = '%s · %s' % (
      ', '.join('%d–%d' % tuple(games) for games in sets),
      i18n.gettext('Παίζουν το τελευταίο σετ' if is_last else come),
    )
    return title, body, flask.url_for('live_watch', ref=live_db.ref)

  for user_db in fans:
    with in_lang(user_db):
      title, body, url = says()
    # Every demo has the same address. The next one takes the place of what is still on a phone
    # without a sound, but for whoever started it.
    again = live_db.demo and user_db.key == live_db.user_key
    send(user_db, title, body, url, tag='live-%s' % live_db.ref, ttl=1800, again=again)
  members = {user_db.key for user_db in fans}
  names = tv_guide.LIVE, tv_follows.RESULTS, tv_follows.MATCH % live_db.ref
  tv_follows.tell_of_match(live_db, says, *names, members=members, of_idol=lambda: says(True))


def _live_title(live_db, player_dbs):
  """'LIVE: Alice – Bob'."""
  names = ' – '.join(player_db.nickname for player_db in player_dbs)
  return '%s: %s' % (live_db.sign, names)


def _starter_of(live_db):
  user_db = live_db.user_key.get()
  return [user_db] if user_db and user_db.active else []


def _live_now(live_key):
  """(a live match, its score, the two who play it), or Nones when one of them is gone."""
  import club_notify
  import live_store

  club_notify.ensure_config()
  live_db = live_key.get(use_cache=False)
  player_dbs = former.there(live_db.player_keys) if live_db else []
  if not player_dbs or not all(player_dbs):
    return None, None, []
  return live_db, live_store.score_of(live_db, datetime.utcnow()), player_dbs


def live_set(live_key, number):
  """A set is over and there is another one: for whoever follows this match on Poures TV. When
  that is the last one they hear it from live_match(). number: of the set, from 1. If it isn't the
  last one that is over, somebody has taken something back."""
  import live_score
  import live_store
  import tv_follows

  live_db, score, player_dbs = _live_now(live_key)
  if not live_db or live_db.status != 'on' or score.winner is not None:
    return
  if len(score.sets) != number:
    live_store.set_goes_on(live_db, number)
    return

  def says():
    title = _live_title(live_db, player_dbs)
    sets = ', '.join('%d–%d' % tuple(games) for games, _one, _side in live_score.shown_sets(score))
    winner_db = player_dbs[score.sets[-1]['winner']]
    body = '%s · %s' % (sets, i18n.gettext('Το σετ το πήρε: {name}', name=winner_db.nickname))
    return title, body, flask.url_for('live_watch', ref=live_db.ref)

  tv_follows.tell_of_match(live_db, says, tv_follows.MATCH % live_db.ref)


def live_over(live_key):
  """How it ended, to the same, and nobody follows it any more. A demo is never saved, so the
  members hear it from here (club_match()), and so does whoever has a bet on it. One off the tour
  isn't either, and that is for off_tour_over()."""
  import club_notify
  import tv_follows

  live_db, score, player_dbs = _live_now(live_key)
  # Somebody has taken back the last point, or put it on again.
  if not live_db or (score.winner is None and live_db.status != 'over'):
    return
  name, mine = tv_follows.MATCH % live_db.ref, score.sets_won

  def says():
    return _result(live_db, score, player_dbs)

  heard = tv_follows.tell_of_match(live_db, says, name) if any(mine) else []
  tv_follows.heard_the_end(live_db, heard)
  tv_follows.forget(name)
  # Its last point and whoever ends it by hand both bring us here.
  if live_db.demo and memcache.add('live:over:%s' % live_db.key.id(), 1, time=24 * 3600):
    for user_db in fans_of(()) if any(mine) else _starter_of(live_db):
      with in_lang(user_db):
        title, body, url = says()
      again, tag = user_db.key == live_db.user_key, 'live-%s' % live_db.ref
      send(user_db, title, body, url, tag=tag, ttl=1800, again=again, but=heard)
    club_notify.tell_settled_on(live_db)


def _result(live_db, score, player_dbs):
  """How it ended, with the winner first: a title, what goes under it, and its address."""
  import live_score

  mine = score.sets_won
  first = int(mine[1] > mine[0])
  a, b = player_dbs[first], player_dbs[1 - first]
  title = '%s %d–%d %s' % (a.nickname, mine[first], mine[1 - first], b.nickname)
  sets = ', '.join(
    '%d–%d' % (games[first], games[1 - first])
    for games, _one, _side in live_score.shown_sets(score)
  )
  return (
    title if live_db.counts else '%s: %s' % (live_db.sign, title),
    sets if score.winner is None else '%s · Game, set & match' % sets,
    flask.url_for('live_watch', ref=live_db.ref),
  )


def off_tour_over(live_key):
  """What follows a saved match follows one off the tour too, which never becomes one: some time
  after its end (live_store.finish()) everybody hears how it went, and so does whoever has a bet on
  it. If the two play on after that, it is news again with another result."""
  import club_notify

  live_db, score, player_dbs = _live_now(live_key)
  if not live_db or live_db.status != 'over' or not any(score.sets_won):
    return
  news = 'live:over:%s:%d-%d' % (live_db.key.id(), *score.sets_won)
  if not memcache.add(news, 1, time=24 * 3600):
    return

  def says():
    return _result(live_db, score, player_dbs)

  tell_the_end(live_db.player_keys, live_key, says, 'live-%s' % live_db.ref)
  club_notify.tell_settled_on(live_db)


###############################################################################
# A club's meetings (meetings.py), to the club's members only
###############################################################################
SOON = timedelta(hours=2)  # a meeting this close to its start is "about to begin"
LATE = timedelta(minutes=30)  # this long after the start, the reminder is no use to anyone


def meeting_line(meeting_db):
  """Whose coming meeting it is, when and what about, in the language of the moment."""
  import meetings

  local = meetings.to_local(meeting_db.starts_at)
  when = i18n.gettext(
    '{day} στις {time}', day=i18n.format_date(local, 'weekday'), time=local.strftime('%H:%M')
  )
  return ' · '.join(filter(None, (meetings.club_name(meeting_db.club), when, meeting_db.topic)))


def meeting_url(meeting_db, part='meetings'):
  return flask.url_for('club_%s' % meeting_db.club) + '#' + part


def meeting_tag(meeting_db):
  return 'meeting-%s' % meeting_db.key.id()


def queue_meeting_asked(meeting_db):
  """A member asked for the club's next meeting, so it is on: the other
  members hear about it."""
  deferred.defer(meeting_asked, meeting_db.key)


def meeting_asked(meeting_key):
  import meetings

  _ = i18n.gettext
  meeting_db = meeting_key.get()
  asker_db = meeting_db.user_key.get() if meeting_db and meeting_db.user_key else None
  if not asker_db:
    return 0
  sent = 0
  for user_db in meetings.members(meeting_db.club):
    if user_db.key == asker_db.key:
      continue
    with in_lang(user_db):
      title = _('{name} ζήτησε Meeting', name=asker_db.nickname or asker_db.name)
      body = '%s. %s' % (meeting_line(meeting_db), _('Είσαι μέσα;'))
      url = meeting_url(meeting_db)
    ttl = ttl_until(meeting_db.starts_at)
    sent += bool(send(user_db, title, body, url, tag=meeting_tag(meeting_db), ttl=ttl))
  return sent


def queue_shaman_named(meeting_db):
  """Somebody was nominated for shaman: they hear of it when it is time."""
  import meetings

  wait = meetings.heard_at(meeting_db) - meeting_db.named_at
  named_at = meeting_db.named_at.isoformat()
  deferred.defer(shaman_named, meeting_db.key, named_at, _countdown=int(wait.total_seconds()))


def shaman_named(meeting_key, named_at):
  """Whoever was nominated at that moment hears of it, unless that was taken back,
  they have answered already or the meeting has begun. True if they did."""
  import meetings

  _ = i18n.gettext
  meeting_db, now = meeting_key.get(), datetime.utcnow()
  if not meeting_db or not meeting_db.named_by or meeting_db.named_at.isoformat() != named_at:
    return False
  user_db = meeting_db.shaman_key.get()
  if not meetings.is_member(user_db, meeting_db.club) or now >= meeting_db.starts_at:
    return False
  with in_lang(user_db):
    title = _('{name} σε προτείνει για shaman', name=meetings.nominator(meeting_db))
    asked = _('Τουλάχιστον {minutes} λεπτά παρουσίαση. Μπορείς;', minutes=meetings.TALK)
    body = '%s. %s' % (meeting_line(meeting_db), asked)
    url = meeting_url(meeting_db, 'shaman')
  ttl = ttl_until(meeting_db.starts_at, now)
  return send(user_db, title, body, url, tag=meeting_tag(meeting_db), ttl=ttl, again=True)


def soon_text(meeting_db, user_db, now):
  """What a meeting that is about to begin is about, and what it means for this
  member: its shaman has the floor, and the others are on mute."""
  import meetings

  _ = i18n.gettext
  said = ''
  if meetings.is_shaman(user_db, meeting_db):
    said = _('Έχεις τον λόγο, τουλάχιστον {minutes} λεπτά.', minutes=meetings.TALK)
  elif meetings.has_shaman(meeting_db):
    shaman_db = meeting_db.shaman_key.get()
    said = _('Shaman: {name}. Εσύ είσαι σε mute.', name=shaman_db.nickname or shaman_db.name)
  elif meetings.can_pass(user_db, meeting_db, now) and now >= meetings.heard_at(meeting_db):
    said = _('{name} σε προτείνει για shaman', name=meetings.nominator(meeting_db)) + '.'
  return ' · '.join(filter(None, (meeting_db.topic, said))) or _('Το Meeting αρχίζει σε λίγο.')


def meetings_soon(now=None):
  """Half an hour before a club's slot (cron.yaml): when its meeting is on,
  the members hear that it is about to begin. A slot nobody asked for stays
  quiet. It rings even over the news that somebody asked for the meeting, and
  a phone that can't take it until well after the start never shows it
  (Lipis got one at 23:35, 2026-12-23). Returns how many heard."""
  import meetings

  now = now or datetime.utcnow()
  sent = 0
  for club in meetings.CLUBS:
    start, meeting_db = meetings.next_up(club, now)
    if not meeting_db or not now <= start <= now + SOON:
      continue
    time = meetings.to_local(start).strftime('%H:%M')
    for user_db in meetings.members(club):
      with in_lang(user_db):
        title = i18n.gettext('{club} στις {time}', club=meetings.club_name(club), time=time)
        body = soon_text(meeting_db, user_db, now)
        in_seat = meetings.can_pass(user_db, meeting_db, now)
        url = meeting_url(meeting_db, 'shaman' if in_seat else 'meetings')
      ttl = ttl_until(start + LATE, now)
      sent += bool(
        send(user_db, title, body, url, tag=meeting_tag(meeting_db), ttl=ttl, again=True)
      )
  return sent


###############################################################################
# A special poker night with no place yet: its host, on the day it is due
###############################################################################
def poker_quiet(now):
  """A night nobody has touched for a while: its host and the admins hear that
  it will close by itself, so that one of them closes it right (Lipis,
  2026-12-25). An invitation only one: the admins on its list. Returns how many heard."""
  import poker_store

  _ = i18n.gettext
  sent = 0
  for night_db in poker_store.remind(now):
    at = poker_store.closes_at(night_db)
    admin_dbs = model.User.query(model.User.admin == True).fetch()  # noqa: E712
    admin_dbs = [db for db in admin_dbs if poker_store.shows_to(db, night_db)]
    host_db = night_db.user_key.get() if night_db.user_key else None
    people = dict((db.key, db) for db in admin_dbs + ([host_db] if host_db else []))
    for user_db in people.values():
      with in_lang(user_db):
        title = _('Τελείωσε η βραδιά πόκερ;')
        body = _(
          'Κλείσ’ τη εσύ, αλλιώς κλείνει μόνη της γύρω στις {time}.',
          time=poker_store.to_local(at).strftime('%H:%M'),
        )
        url = flask.url_for('poker_night', ref=night_db.ref)
      tag = 'poker-quiet-%s' % night_db.ref
      sent += bool(send(user_db, title, body, url, tag=tag, ttl=ttl_until(at, now)))
  return sent


def new_host(night_db, user_db, by_db):
  """Whoever runs the Poker club gave them a night that is coming or on. Of an
  invitation only one a locked screen says nothing, like in poker_notify.py."""
  import poker_notify
  import poker_store

  _ = i18n.gettext
  with in_lang(user_db):
    name = signed(by_db, clubs.POKER)
    if night_db.secret:
      title = _('Είσαι ο οικοδεσπότης')
      body = _('Από: {name}. Μην το πεις σε κανέναν. Πάτα για να δεις τη λίστα.', name=name)
      url = poker_notify.link(night_db)
    else:
      title = _('Είσαι ο οικοδεσπότης στο πόκερ')
      body = _(
        '{when}. Η βραδιά ήρθε σε σένα από: {name}. Εσύ πατάς για όλους και την κλείνεις.',
        when=poker_store.when_text(night_db),
        name=name,
      )
      url = flask.url_for('poker_night', ref=night_db.ref)
  return send(user_db, title, body, url, tag='poker-host-%s' % night_db.ref, by=by_db.key)


def poker_places(today):
  import poker_store

  _ = i18n.gettext
  sent = 0
  for night_db in poker_store.places_due(today):
    host_db = night_db.user_key.get() if night_db.user_key else None
    if not host_db:
      continue
    with in_lang(host_db):
      title = poker_store.name_text(night_db)
      body = _('Πού παίζουμε; Σήμερα επιβεβαιώνεται η γιάφκα.')
      url = flask.url_for('poker_edit', ref=night_db.ref)
    sent += bool(send(host_db, title, body, url, tag='poker-place-%s' % night_db.ref))
  return sent


def gus_dealt(night_key):
  """The host of a poker night that is over sat down against Gus Hansen (poker_gus.py):
  everybody else who was there hears it, to come and shout. Only while it lasts."""
  import poker_gus
  import poker_store

  _ = i18n.gettext
  night_db = night_key.get()
  if not night_db or not poker_gus.thinking(night_db):
    return
  people = poker_store.user_dbs(night_db)
  host_db = people.pop(int(night_db.gus['player'][1:]), None) or night_db.user_key.get()
  for user_db in people.values():
    with in_lang(user_db):
      title = _('{name} απέναντι στον Gus Hansen', name=host_db.nickname or host_db.name)
      body = _('Ένα χέρι, μία κίνηση. Έλα να φωνάξεις.')
      url = flask.url_for('poker_night', ref=night_db.ref, _anchor='gus')
    send(user_db, title, body, url, tag='poker-gus-%s' % night_db.ref, ttl=GUS_TTL)


###############################################################################
# Their own year in review (my_year.py), once, at noon on Christmas Day
###############################################################################
def year_text(stats, year):
  """(title, body, url) for a member whose year is ready, in the language of
  the moment."""
  _ = i18n.gettext
  body = i18n.plural(stats['matches'], '1 αγώνας', '{n} αγώνες').format(n=stats['matches'])
  if stats['wins']:
    body += ', ' + i18n.plural(stats['wins'], '1 νίκη', '{n} νίκες').format(n=stats['wins'])
  return (
    _('Το {year} σου είναι έτοιμο', year=year),
    _('{numbers} και μια εικόνα για το Instagram.', numbers=body),
    flask.url_for('my_year', year=year),
  )


def year_ready(today=None):
  """Everyone who played this year and has a device on. Each year is told
  once, whatever happens to the job. No email. Returns how many heard."""
  import match_cache
  import my_year
  import review
  import slam_store

  today = today or slam_store.today()
  if not my_year.is_ready_day(today):
    return 0
  story = review.year_review(match_cache.rows(), today.year)
  if not story:
    return 0
  sent = 0
  for stats in story['players']:
    user_db = stats['player'].get()
    if not user_db or not user_db.active or (user_db.year_told or 0) >= today.year:
      continue
    if not has_devices(user_db):
      continue
    user_db.year_told = today.year
    user_db.put()
    with in_lang(user_db):
      title, body, url = year_text(stats, today.year)
    sent += bool(send(user_db, title, body, url, tag='year-%d' % today.year))
  return sent


###############################################################################
# A number of a member's own life, as their clubs count it (worlds.py), on the
# day it comes. To themselves only (Lipis, 2026-12-23)
###############################################################################
def number_text(found):
  """(title, body, url) for the numbers of one day, [(club, its name, mark)],
  in the language of the moment."""
  import panta_rhei

  _ = i18n.gettext
  # Two clubs may count the same weeks, so each number is said once.
  numbers = dict.fromkeys(
    _('{number} στις {time}', number=mark.title, time=panta_rhei.hour(mark.at))
    for _club, _name, mark in found
  )
  return (
    ' · '.join(mark.note for _club, _name, mark in found),
    _(
      '{club}: σήμερα κλείνεις {numbers}.',
      club=', '.join(name for _club, name, _mark in found),
      numbers=', '.join(numbers),
    ),
    flask.url_for('panta_rhei', club=found[0][0]),
  )


def numbers(now=None):
  """Every morning (cron.yaml): each member with a device on whose life comes
  to a number today hears about it, once, and nobody else does. A phone that
  is off all day never shows it. Returns how many heard."""
  import panta_rhei
  import worlds

  now = now or datetime.utcnow()
  today = panta_rhei.to_local(now).date()
  ttl = ttl_until(panta_rhei.midnight(today + timedelta(days=1)), now)
  sent = 0
  for user_db in ndb.get_multi(list(on_keys())):
    if not panta_rhei.has_world(user_db):
      continue
    with in_lang(user_db):
      found = worlds.due(panta_rhei.born(user_db), user_db.club_tags_keys(), today)
      # The job may run again.
      if not found or not memcache.add('panta-rhei-%s-%s' % (user_db.key.id(), today), 1, time=TTL):
        continue
      title, body, url = number_text(found)
    sent += bool(send(user_db, title, body, url, tag='panta-rhei', ttl=ttl))
  return sent


###############################################################################
# To the admins: someone joined or signed in, next week's birthdays. In English,
# like the admin pages: whoever has no device on
# finds the same things on the Admin home.
###############################################################################
def queue_admins(title, body, url, tag, skip=None):
  deferred.defer(to_admins, title, body, url, tag, skip)


def to_admins(title, body, url, tag, skip=None):
  """Returns how many admins heard. skip: the id of the member it's about."""
  import club_notify

  club_notify.ensure_config()
  admin_dbs = model.User.query(model.User.admin == True).fetch()  # noqa: E712
  return sum(
    send(user_db, title, body, url, tag=tag) for user_db in admin_dbs if user_db.key.id() != skip
  )


def hears(user_db):
  """What the notifications are about for them. In the language of whoever is looking."""
  if user_db.outsider:
    return i18n.gettext('Θα μαθαίνεις εδώ πώς πάει ο παίχτης σου.')
  if bets.can_see(user_db):
    return i18n.gettext('Θα μαθαίνεις εδώ για στοιχήματα και αγώνες.')
  return i18n.gettext('Θα μαθαίνεις εδώ τα νέα των club.')


def test(user_db):
  """Right after turning them on, so the member sees that it works."""
  with in_lang(user_db):
    title, body = i18n.gettext('Οι ειδοποιήσεις άνοιξαν'), hears(user_db)
    url = flask.url_for('box_home' if user_db.outsider else 'profile')
  return send(user_db, title, body, url, tag='push-on')
