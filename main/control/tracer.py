"""The patterns in the numbers of the Agents (tracer.py): the cards on the page of their club, and
the chip next to the name on their own pages. None of it is for anybody else, not even for an
admin from outside, as with the rule book.

Whatever a card doesn't light is not on the page at all: the digits of somebody else never leave
the server."""

import collections

import flask

import auth
import clubs
import meetings
import tracer
import util

from .history import agents_members
from .history import viewer
from .invite import tapped_or_400

from main import app

ANSWERS = ('asked', 'luck')
WORTH_SAYING = 5  # one in so many, or the odds are nothing to talk about

# user: whose number it is, and mine: whether they are the one who is looking. find: None for a
# member without a number. cells, caption: what the card shows of it. said: one of ANSWERS, or ''
# while the other Agents don't see it. mark: what their answer will be about.
Card = collections.namedtuple('Card', 'user mine find cells caption said mark')


def is_agent(user_db):
  return meetings.is_member(user_db, clubs.AGENTS)


def all_of_them():
  """[(member, their digits, the pattern, what they said about it, its mark)] of every Agent
  with a number, the rarest first. The same for whoever is looking."""
  member_dbs, numbers, answers = {}, {}, {}
  for user_db in sorted(agents_members(), key=lambda db: db.key.id()):
    phone = util.phone_digits(user_db.phone)
    if phone:
      who = user_db.key.id()
      country, digits = phone
      member_dbs[who] = user_db
      numbers[who] = (digits, tracer.GIVEN.get(country, 1))
      answers[who] = (user_db.trace or '').split()
  found = tracer.pick(numbers, {who: said[1] for who, said in answers.items() if said})
  rows = []
  for who, find in found.items():
    digits, mark = numbers[who][0], tracer.mark(numbers[who][0], find)
    said = answers[who][0] if mark in answers[who] else ''
    rows.append((member_dbs[who], digits, find, said, mark))
  return sorted(rows, key=lambda row: -row[2].score)


def cards(me):
  """Those that they may see: their own first, then of whoever has said something about theirs,
  and of whoever has given them the number anyway."""
  mine = [Card(me, True, None, [], '', '', '')]
  others = []
  for user_db, digits, find, said, mark in all_of_them():
    is_mine = user_db.key == me.key
    if is_mine or said or me.sees_phone_of(user_db):
      cells = tracer.cells(digits, find, is_mine)
      card = Card(user_db, is_mine, find, cells, tracer.caption(digits, find), said, mark)
      if is_mine:
        mine = [card]
      else:
        others.append(card)
  return mine + others


@app.template_global()
def agents_numbers():
  """For the page of the club: None for whoever isn't in it."""
  me = viewer()
  return cards(me) if is_agent(me) else None


@app.template_global()
def number_chip(user_db):
  """The card of this member, for next to the name on their own page. None without a pattern, or
  when whoever is looking doesn't see it."""
  me = viewer()
  if not is_agent(me) or not is_agent(user_db):
    return None
  return next((card for card in cards(me) if card.user.key == user_db.key and card.find), None)


@app.route('/clubs/agents/number/', methods=['POST'])
@auth.login_required
def agents_number():
  """Chance, or asked for? Either answer shows it to all the Agents, and no answer hides it
  again. It is about what was on their screen: when the pattern is another one by now, nothing
  is saved, and the page asks about that."""
  me = auth.current_user_db()
  mine = cards(me)[0] if is_agent(me) else None
  if not mine or not mine.find:
    flask.abort(404)
  tapped_or_400()
  said = flask.request.form.get('say', '')
  if said not in ('', *ANSWERS):
    flask.abort(400)
  if flask.request.form.get('mark') == mine.mark:
    me.trace = f'{said} {mine.mark}' if said else ''
    me.put()
  return flask.redirect(flask.url_for('club_agents', _anchor='numbers'))


app.jinja_env.globals.update(
  number_line=tracer.line, number_proof=tracer.proof, worth_saying=WORTH_SAYING
)
