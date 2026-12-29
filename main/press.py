"""The press conference after a match (Lipis, 2026-12-28).

1. Each of the two who played gets one question on the page of the match, by how it went for
   them and what it was for. The reporter of Poures TV asks it, always the same one: there is
   nothing to pick.
2. The answer is one line. Nobody has to give one, nobody is reminded and there is no
   deadline: the old matches can have theirs too. Until somebody says something, only the
   two of them see that there is a press conference.
3. Everybody who sees the match reads it, there and on its story picture (match_story.py).
4. They can change their words whenever they like, and an empty line takes them back. An
   admin can take back anybody's.

The question is kept with the answer: when the score is put right later, or the questions
here change, it still says what they were asked."""

import zlib

from google.appengine.ext import ndb

import match_photos
import model

MOST = 100  # letters

QUESTIONS = {
  # The final of a Slam, and a place in it.
  'title': ('Πού θα μπει το κύπελλο;',),
  'semi_final': ('Κοιμάσαι πριν από ένα Final;',),
  # It settled a bet: for whoever won that, and for the other.
  'pays': ('Έφερες πορτοφόλι;',),
  'eats': ('Τι θα παραγγείλεις;',),
  'win': (
    'Ποιο ήταν το μυστικό;',
    'Πού κρίθηκε;',
    'Σε ποιον αφιερώνεις τη νίκη;',
    'Το περίμενες;',
    'Τι είπες στον καθρέφτη;',
  ),
  'loss': (
    'Τι πήγε στραβά;',
    'Τι θα αλλάξεις στη ρεβάνς;',
    'Ποια είναι η δικαιολογία;',
    'Έφταιγε ο αέρας ή η ρακέτα;',
  ),
  'draw': (
    'Ποιος κέρδισε στην πραγματικότητα;',
    'Σου φτάνει η ισοπαλία;',
  ),
}


def _id(match_db, user_key):
  return '%s-%s' % (match_db.key.id(), user_key.id())


def question(match_db, user_key, stake=()):
  """What one of the two is asked. stake: what the match was for (headlines.at_stake)."""
  won = match_db.player1_key == user_key  # the winner is always the first
  if match_db.player1_sets == match_db.player2_sets:
    kind = 'draw'
  elif won and 'title' in stake:
    kind = 'title'
  elif 'bet' in stake or 'bet_lost' in stake:
    kind = 'pays' if won == ('bet' in stake) else 'eats'
  elif won and 'semi_final' in stake:
    kind = 'semi_final'
  else:
    kind = 'win' if won else 'loss'
  asked = QUESTIONS[kind]
  return asked[zlib.crc32(_id(match_db, user_key).encode()) % len(asked)]


def of(match_db):
  """What they said, the winner first."""
  keys = [
    ndb.Key(model.MatchQuote, _id(match_db, user_key))
    for user_key in (match_db.player1_key, match_db.player2_key)
  ]
  return [quote_db for quote_db in ndb.get_multi(keys) if quote_db]


def clean(answer):
  """One line of it, without the quotation marks: those come with the look."""
  return ' '.join(answer.split()).strip('"“”„«» ')[:MOST].strip()


def save(match_db, user_key, answer, stake=()):
  """In the place of what they said before. Returns False if they may not."""
  if not match_photos.played(match_db, user_key):
    return False
  quote_id, answer = _id(match_db, user_key), clean(answer)
  quote_db = model.MatchQuote.get_by_id(quote_id)
  if answer:
    quote_db = quote_db or model.MatchQuote(
      id=quote_id,
      match_key=match_db.key,
      user_key=user_key,
      question=question(match_db, user_key, stake),
    )
    quote_db.answer = answer
    quote_db.put()
  elif quote_db:
    quote_db.key.delete()
  return True


def match_deleted(match_key):
  _delete(model.MatchQuote.match_key == match_key)


def forget(user_keys):
  """What a deleted member said goes with them, their matches stay."""
  for user_key in user_keys:
    _delete(model.MatchQuote.user_key == user_key)


def _delete(which):
  ndb.delete_multi(model.MatchQuote.query(which).fetch(keys_only=True))
