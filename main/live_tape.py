"""What happened to a live match, for whoever wasn't there: who opened it, every set, the last
tap before nobody counted any more, when it closed by itself, who put it on again and how it
ended, each with its time. And the same as a tape, a strip as long as the match with a line
for every tap: one look says when they played and when they forgot about it.

All of it comes out of what the match keeps, its taps and its log (live_store.happened()).
Plain module: no App Engine imports.
"""

import live_score

OPENED, STARTED, SET, WON, LAST = 'opened', 'started', 'set', 'won', 'last'
# The pieces of the tape: before the first tap, while they counted, after the last one, and
# off the air. When somebody puts a match on that had ended, whatever was between isn't on it.
WARM, PLAY, QUIET, HOLD, CUT = 'warm', 'play', 'quiet', 'hold', 'cut'
ENDS = ('over', 'cancelled')


def in_order(actions, log):
  """(a tap or None, something of the log or None), as they came. What somebody taps after the
  end isn't one of them: it only puts the score right."""
  waiting, is_over = list(log), False
  for number, action in enumerate([*actions, None]):
    while waiting and (action is None or waiting[0]['after'] <= number):
      one = waiting.pop(0)
      is_over = one['what'] in ENDS or (is_over and one['what'] != 'on')
      yield None, one
    if action and not action.get('undone') and not is_over:
      yield action, None


def events(opened, by, actions, log):
  """[{'what', 'at', 'by', 'score'}], the oldest first: `opened` with who did it, what the taps
  say (STARTED, SET, WON, LAST), and the log as it is. by is as in the actions, None when it
  happened by itself, and score is how the match was by then. The first one has the `sets`
  that they had already, and a set the `side` that won it."""
  score = live_score.Score()
  found = [{'what': OPENED, 'at': opened, 'by': by, 'score': '', 'sets': None}]
  last = None  # the last tap, until something says more

  def note(what, at, by, **more):
    found.append({'what': what, 'at': at, 'by': by, 'score': score.text(), **more})

  for action, one in in_order(actions, log):
    if one:
      if last and one['by'] is None:
        found.append(last)
      last = None
      more = {key: value for key, value in one.items() if key not in ('what', 'at', 'by', 'after')}
      note(one['what'], live_score.parse(one['at']), one['by'], **more)
      continue
    sets, is_new = len(score.sets), score.started is None
    score.apply(action)
    if action['kind'] == live_score.HAD:
      if len(found) == 1:
        found[0]['sets'] = action['sets']
      continue
    at, who = live_score.parse(action['at']), action.get('by') or 'chair'
    if is_new and score.started:
      note(STARTED, at, who)
    last = {'what': LAST, 'at': at, 'by': who, 'score': score.text()}
    if len(score.sets) > sets:
      last = None
      note(SET if score.winner is None else WON, at, who, side=score.sets[-1]['winner'])
  for event in found:
    if event['what'] == 'fixed':
      event['score'] = live_score.replay(actions).text()
  return found


def tape(opened, actions, log, now):
  """[{'kind', 'start', 'end', 'taps'}], one piece after the other, from when it was opened
  until it was over, or until now. taps: when they were, from 0 at the start of a piece to 1."""
  strip, kind, last = [], WARM, None
  start = opened

  def cut(end, kind):
    nonlocal start
    if end > start:
      strip.append({'kind': kind, 'start': start, 'end': end})
      start = end

  for action, one in in_order(actions, log):
    if action:
      if action['kind'] != live_score.HAD:
        last = live_score.parse(action['at'])
        if kind == WARM:
          cut(last, WARM)
        kind = PLAY
      continue
    at = live_score.parse(one['at'])
    if one['what'] == 'on':
      cut(at, kind)
      kind = PLAY if last else WARM
    elif one['what'] == 'closed' or one['what'] in ENDS:
      if kind == PLAY:
        cut(last, PLAY)
      cut(at, HOLD if kind == HOLD else QUIET)
      kind = HOLD if one['what'] == 'closed' else CUT
  if kind != CUT:
    cut(now, kind)

  times = [live_score.parse(action['at']) for action, _one in in_order(actions, log) if action]
  for piece in strip:
    length = (piece['end'] - piece['start']).total_seconds()
    inside = {at for at in times if piece['kind'] == PLAY and piece['start'] <= at <= piece['end']}
    piece['taps'] = sorted((at - piece['start']).total_seconds() / length for at in inside)
  return strip
