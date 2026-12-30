"""The voice that a special poker night begins with: the announcer of the World Series of
Poker, in a video on its own channel on YouTube. It plays in the player of YouTube, with the
link to it underneath. Nothing of it is kept here, its sound isn't taken out of it, and
nothing of ours lies over it: whatever we add is around the player. Plain module: no App
Engine imports.

Everything goes by the seconds of that video. On the screen of the host it is the whole show
(poker/deal_show.html), on Poures TV it is what comes before the table (tv/night/final.html),
and the screens in the room write the words as they are said (poker/room.html)."""

VIDEO = 'ypSK0aHDCu4'
TITLE = 'BRUCE BUFFER GREATEST OPENING OF ALL TIME!'
CHANNEL = 'World Series of Poker'
URL = 'https://www.youtube.com/watch?v=%s' % VIDEO

# Seconds of the video.
FROM = 47  # YouTube begins only at whole ones
TABLE = (66, 83.6)  # he presents a final table, and we present ours
DEAL = 87.2  # his last words: the night begins with them
ROAR = 88.4  # and here everybody else is louder than he is
UNTIL = 94
# What is on the big sign, and from when.
SAYS = (
  (48.1, 'AND NOW'),
  (51.7, 'THIS IS THE MOMENT'),
  (57.4, ''),
  (61.6, 'IT’S TIME!'),
  (65.6, ''),
  (84.4, 'SHUFFLE UP'),
  (DEAL, 'AND DEAL!'),
)


def settings():
  """What a script needs to know (site/deal-show.ts, site/poker-tv.ts, poker/room.html)."""
  return {
    'video': VIDEO,
    'title': '%s · %s' % (TITLE, CHANNEL),
    'from': FROM,
    'table': TABLE,
    'deal': DEAL,
    'roar': ROAR,
    'until': UNTIL,
    'says': SAYS,
  }
