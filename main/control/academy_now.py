"""What waits on the bench of the Academy (control/academy.py) for whoever has the runners and the
riders: the first card there, and the taps in it.

1. Whoever is new on the site or asks for running or riding, with the day they came and what to
   do with them (newcomers.py).
2. Whoever has a new record waits for a good word, one for all the records of the same day. It
   goes to WhatsApp, and the tap that opens it is what says that it was said
   (site/academy-now.ts).
3. Whoever has signed for a diploma waits for the other signature (diplomas.py). All of them are
   one row, that opens the paper of whoever has waited the longest, and from there comes the next.

What was done stays in the card until the day is over, for whatever comes next: a welcome, or the
word again. When something new waits, whoever has the Academy hears it on their phone, and it is
in the bar on top (branch_desk.py). While they have no device on, the page offers it here."""

import collections
from datetime import date
from datetime import datetime
from datetime import timedelta

import flask

import academy
import academy_store
import branch_desk
import clubs
import coach
import diplomas
import i18n
import invites
import model
import newcomers
import push
import slam_store
import util

from i18n import gettext as _

from main import app
from .academy import may_or_404
from .academy import name_of
from .academy import record_text
from .academy import said
from .academy import squad
from .academy import whatsapp
from .team import TeamTapForm
from .team import tapped_or_400

SPORTS = {clubs.MARATHON: 'Τρέξιμο', clubs.CYCLING: 'Ποδήλατο'}

# Whoever has new records of one day, what they are with their numbers, and whether somebody has
# said a good word for them today. key: what is kept of it. send: the way to say it.
Bravo = collections.namedtuple('Bravo', 'member day records said key send')


###############################################################################
# What there is
###############################################################################
def bravo_key(user_id, day):
  return 'bravo-%s-%s' % (user_id, day)


def bravos(me, entries, today):
  """The last one first. Nobody waits for a good word of their own."""
  owner = academy_store.branch().owner
  by_day = collections.defaultdict(list)
  for entry in entries:
    if entry.member.key not in (me.key, owner.key):
      for type_id, record in entry.athlete.records.items():
        if record.date and today - coach.NEW <= record.date <= today:
          by_day[record.date, entry.member.key].append((entry.member, type_id, record.value))
  seen, rows = branch_desk.seen_to(newcomers.BRANCH), []
  for (day, member_key), found in sorted(by_day.items(), key=lambda row: row[0][0], reverse=True):
    key = bravo_key(member_key.id(), day)
    if seen.get(key, today) == today:
      member = found[0][0]
      records = [(_(coach.NAMES[one]), record_text(one, value)) for _db, one, value in found]
      shown = ', '.join('%s: %s' % record for record in records)
      line = said('{records}. Μπράβο! Το είδαμε.', records=shown)
      send = whatsapp(me, member, line, 'Poures Academy')
      rows.append(Bravo(member, day, records, key in seen, key, send))
  return rows


def waits(user_db):
  """For the branch (branches.py)."""
  if not academy_store.branch():
    return []
  today = slam_store.today()
  records = bravos(user_db, squad(today, logs=False).entries, today)
  # Whoever signs again after a no is news again.
  papers = [
    branch_desk.Thing('diploma-%d-%s' % (one.key.id(), paper.signed), 'diploma', one)
    for one, paper in diplomas.waiting()
  ]
  return [
    *papers,
    *newcomers.things(user_db),
    *(branch_desk.Thing(one.key, 'bravo', one.member) for one in records if not one.said),
  ]


def told_of(things):
  """(title, body) of the notification with all of them."""
  new = [name_of(one.member) for one in things if one.kind == 'new']
  best = [name_of(one.member) for one in things if one.kind == 'bravo']
  signs = [name_of(one.member) for one in things if one.kind == 'diploma']
  if len(things) == 1:
    if signs:
      return _('{name} θέλει δίπλωμα', name=signs[0]), _('Λείπει μόνο η υπογραφή σου.')
    if new:
      return _('{name} ήρθε στους Πουρέδες', name=new[0]), _('Τρέξιμο, ποδήλατο ή κάπου αλλού;')
    return _('Νέο ρεκόρ: {name}', name=best[0]), _('Περιμένει ένα μπράβο.')
  lines = [_('Ήρθαν: {names}.', names=', '.join(new))] if new else []
  lines += [_('Νέα ρεκόρ: {names}.', names=', '.join(dict.fromkeys(best)))] if best else []
  lines += [_('Για υπογραφή: {names}.', names=', '.join(signs))] if signs else []
  return _('Σε περιμένουν {n}', n=len(things)), ' '.join(lines)


def came_words(user_db, today):
  """When they came, None for whoever the admin had in the club all along."""
  day = newcomers.came_on(user_db)
  if not day:
    return None
  if day >= today - timedelta(1):
    return _('Ήρθε σήμερα') if day == today else _('Ήρθε χθες')
  style = 'weekday' if today - day <= newcomers.NEW else 'long'
  return _('Ήρθε: {day}', day=i18n.format_date(day, style))


def sports(keys):
  """'running, cycling': for the middle of a sentence."""
  return ', '.join(_(SPORTS[key]) for key in keys).lower()


def invitation_text(me, user_db, club):
  """The call, to send by hand as well: they may have no notifications on."""
  link = util.site_root() + flask.url_for('club_invitation', key=club)
  line = _('Έλα μαζί μας: {what}. Πες ναι εδώ, μετά άσε το κινητό και πάμε:', what=sports([club]))
  return whatsapp(me, user_db, line, link, 'Poures Academy')


def welcome(me, user_db, club):
  """For whoever just got in: the page of the club has what comes next."""
  link = util.site_root() + flask.url_for('club_%s' % club) + '#join'
  line = _('Καλώς ήρθες στην παρέα! Βάλε το ρολόι σου εδώ, μετά άσε το κινητό και πάμε:')
  return whatsapp(me, user_db, line, link, 'Poures Academy')


def shown(me, row, today):
  """A newcomers.Row for the page. send: (the way to say something to them, what is on its
  button), or None."""
  send = None
  if row.inside:
    send = welcome(me, row.member, row.inside[0]), _('Πες ένα γεια')
  elif row.called:
    send = invitation_text(me, row.member, row.called[0]), _('Και στο WhatsApp')
  return {
    'member': row.member,
    'came': came_words(row.member, today),
    'asks': [(club, sports([club])) for club in row.asks],
    'called': sports(row.called),
    'inside': sports(row.inside),
    'free': [(club, SPORTS[club]) for club in row.free],
    'send': send,
  }


def card_of(me, entries, today):
  """What macro/academy_now.html shows. waits: how many of them somebody has to see to. push_key:
  for the switch of the notifications, while they have it on nowhere."""
  desk, good_words = newcomers.desk(me), bravos(me, entries, today)
  is_owner = academy_store.branch().owner.key == me.key
  papers = [user_db for user_db, _paper in diplomas.waiting()]
  waits = len(papers) + len(desk.waits) + sum(not one.said for one in good_words)
  if is_owner:
    branch_desk.counted(newcomers.BRANCH, waits)
  return {
    'is_owner': is_owner,
    'waits': waits,
    'papers': papers,
    'people': [shown(me, row, today) for row in desk.waits],
    'done': [shown(me, row, today) for row in desk.today],
    'called': [shown(me, row, today) for row in desk.called],
    'bravos': good_words,
    'push_key': push.public_key() if is_owner and not push.has_devices(me) else '',
    'tap': TeamTapForm(),
  }


###############################################################################
# The taps
###############################################################################
def somebody_or_404(user_id):
  user_db = model.User.get_by_id(user_id)
  return user_db if user_db and user_db.active and not user_db.outsider else flask.abort(404)


def back():
  return flask.redirect(flask.url_for('academy_bench'))


@app.route('/academy/bench/new/<int:user_id>/', methods=['POST'])
def newcomer_tap(user_id):
  """What to do with somebody: yes-<club> or no-<club> to what they ask, call-<club>, or
  elsewhere for whoever isn't for these two."""
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  user_db, do = somebody_or_404(user_id), flask.request.form.get('do', '')
  (what, _dash, club), name, now = do.partition('-'), name_of(user_db), datetime.utcnow()
  if what == 'elsewhere':
    newcomers.ignore(user_db)
    done = True
    text = _('{name}: δεν θα ξαναρωτήσουμε, εκτός αν ζητήσει να μπει.', name=name)
  elif club not in academy.CLUBS or what not in ('yes', 'no', 'call'):
    flask.abort(400)
  elif what == 'call':
    done = newcomers.call(me, user_db, club, now)
    text = _('{name}: η πρόσκληση φεύγει σε δέκα λεπτά.', name=name)
  else:
    done = newcomers.answer(me, user_db, club, what == 'yes', now)
    text = _('{name} είναι μέσα.' if what == 'yes' else '{name}: όχι αυτή τη φορά.', name=name)
  if not done:
    flask.flash(_('Κάποιος πρόλαβε. Δες τη λίστα.'), category='warning')
  elif what == 'yes':
    flask.flash(text, category='success')
  else:
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('newcomer_undo', user_id=user_id, do=do))
  return back()


@app.route('/academy/bench/new/<int:user_id>/<do>/undo/', methods=['POST'])
def newcomer_undo(user_id, do):
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  user_db, (what, _dash, club) = somebody_or_404(user_id), do.partition('-')
  if what == 'elsewhere':
    newcomers.bring_back(user_db)
  elif club in academy.CLUBS and what == 'call':
    newcomers.call_off(me, user_db, club, datetime.utcnow())
  elif club in academy.CLUBS and what == 'no':
    invites.decide_again(club, me, user_id, datetime.utcnow())
  else:
    flask.abort(404)
  return back()


@app.route('/academy/bench/bravo/<int:user_id>/<day>/', methods=['POST'])
def bravo_said(user_id, day):
  """Somebody said the good word for the records of that day."""
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  try:
    key = bravo_key(user_id, date.fromisoformat(day))
  except ValueError:
    flask.abort(404)
  branch_desk.see_to(newcomers.BRANCH, [key], slam_store.today())
  return back()
