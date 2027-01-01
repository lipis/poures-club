"""Suggest one (Lipis, 2026-12-28): somebody for an empty seat in the box of a player, and a
player for whoever looks for one (teams.py). They come one at a time, each with one reason.
The reasons are for fun and they are all true: they come from the matches, from the ranking
and from who works for whom. Pure, on what the pages know already."""

import collections

import teams

# text: why them, with its values. score: the best one comes first.
Idea = collections.namedtuple('Idea', 'who text values score')

MOST = 5  # suggestions before it starts again
BEATEN = 3  # by somebody so many times, and they know something
OFTEN = 5  # matches between two people
ROW = 3  # wins or losses, and somebody has to do something
AWAY = 30  # days without a match
# Whoever is good at tennis is of use there. The rest only need to talk.
ON_COURT = (*teams.COACHES, 'partner')
# {a seat: another club of theirs that helps there, and why}.
ALSO = {
  'fitness': ('marathon', 'Τρέχει για ευχαρίστηση. Κάτι θα σου κολλήσει.'),
  'agent': ('poker', 'Παίζει πόκερ. Δεν θα καταλάβουν ποτέ τι ζητάτε.'),
  'press': ('chess', 'Παίζει σκάκι. Θα σκεφτεί πριν μιλήσει.'),
}


def _varied(ideas):
  """The best ones first, and every reason once before one comes again."""
  said, rounds = collections.Counter(), []
  for idea in sorted(ideas, key=lambda idea: -idea.score):
    rounds.append((said[idea.text], idea))
    said[idea.text] += 1
  return [idea for _round, idea in sorted(rounds, key=lambda pair: pair[0])]


def _member(person, role, rival):
  """Why another member. rival: how it goes between the two, as in tennis_profile.rivals(),
  None when they have never played."""
  place = person.worker.place
  if role in ON_COURT:
    if rival and rival.tally.lost >= max(BEATEN, rival.tally.won):
      lost = rival.tally.lost
      return 'Σε κέρδισε {n} φορές. Ξέρει τι φταίει.', {'n': lost}, 100 + lost
    if place == 1:
      return 'Το No. 1 του club. Κάτι θα ξέρει.', {}, 90
  club, why = ALSO.get(role, (None, None))
  if club in person.worker.club_tags_keys():
    return why, {}, 80
  if rival and rival.tally.played >= OFTEN:
    played = rival.tally.played
    return 'Έχετε παίξει {n} φορές. Ξέρει τον δρόμο.', {'n': played}, 40 + min(played, 30)
  if place and role in ON_COURT:
    return 'No. {n} στη βαθμολογία.', {'n': place}, 30 - place
  if not person.worker.plays_tennis:
    return 'Δεν παίζει τένις. Γνώμη θα έχει σίγουρα.', {}, 10 if role in ON_COURT else 45
  return 'Η θέση πάει γάντι.', {}, 5


def _staff(person):
  """Why somebody who comes from outside."""
  if person.offer:
    return 'Δεν έχει υπογράψει ακόμα πουθενά.', {}, 25
  if getattr(person, 'place', None) and person.record.elo > 0.5:
    values = {'n': person.place, 'elo': round(person.record.elo)}
    return 'No. {n} στην κατάταξη προπονητών, +{elo} Elo.', values, 95 - person.place
  if not person.players:
    return 'Χωρίς παίχτη αυτή τη στιγμή. Το σηκώνει με την πρώτη.', {}, 60
  names = ', '.join(user_db.nickname for user_db in person.players)
  return 'Δουλεύει ήδη με: {name}.', {'name': names}, 50


def for_seat(role, crew, fits, met):
  """[Idea] for a seat, who: a teams.Person. crew: the members who can take it, fits: whoever
  of the staff can. met: {the key of whoever the player has played: their Rival}."""
  ideas = [Idea(one, *_member(one, role, met.get(one.worker.key))) for one in crew]
  return _varied(ideas + [Idea(one, *_staff(one)) for one in fits])[:MOST]


def _player(user_db, jobs, today, in_finals, for_coach):
  is_alone = for_coach and not any(job.is_coach for job in jobs)
  streak = user_db.streak or 0
  days = (today - user_db.last_match).days if user_db.last_match else 0
  if streak <= -ROW and is_alone:
    text = '{n} ήττες στη σειρά και κανείς να φωνάξει. Σε χρειάζεται.'
    return text, {'n': -streak}, 100 - streak
  if in_finals and is_alone:
    return 'Πάει στα Finals χωρίς προπονητή. Πρόλαβε.', {}, 95
  if user_db.place == 1 and is_alone:
    return 'Το No. 1 παίζει χωρίς προπονητή.', {}, 90
  if streak <= -ROW and not for_coach:
    text = '{n} ήττες στη σειρά. Κάποιος πρέπει να τις εξηγήσει στον τύπο.'
    return text, {'n': -streak}, 80 - streak
  if days >= AWAY:
    return 'Έχει να παίξει {n} μέρες. Κάποιος πρέπει να πάρει τηλέφωνο.', {'n': days}, 70
  if streak >= ROW:
    return '{n} νίκες στη σειρά. Έλα όσο είναι νωρίς.', {'n': streak}, 60 + min(streak, 9)
  if not jobs:
    return 'Το box είναι άδειο. Διαλέγεις θέση.', {}, 40
  return 'Έχει μια θέση και για σένα.', {}, 10


def for_worker(player_dbs, jobs, today, finalists=(), for_coach=True):
  """[Idea] for whoever looks for a player, who: a model.User, and all of them, as whoever
  taps can want any. jobs: everybody's in tennis that are on. finalists: the ids of whoever
  plays the Poures Finals. for_coach: whoever looks is one, and not an agent, say."""
  boxes = collections.defaultdict(list)
  for job in jobs:
    boxes[job.user.key].append(job)
  ideas = [
    Idea(db, *_player(db, boxes[db.key], today, db.key.id() in finalists, for_coach))
    for db in player_dbs
  ]
  return _varied(ideas)
