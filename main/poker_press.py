"""What the papers and the posts say on the night on Poures TV (poker_tv.py), before the
first hand: the old gang is back together after all those years, on the big stage, and
nobody cares. Headlines only, no faces and no comments (Lipis, 2026-12-30).

All of it is about the characters (poker_cast.py), who are nobody of us, and about the New
York of those years. The city speaks English, so nothing here goes through i18n: what it
was all about, for whoever wasn't born yet, is under the screen in the language of the page
(control/poker_tv.py).

A new line is one more line here. Plain module: no App Engine imports."""

from collections import namedtuple
from datetime import timedelta
from itertools import zip_longest

from poker_club import PUB
import poker_tv

# {persona: (what the paper says, what they post themselves)}
GANG = {
  'mads-allinsen': (
    'MAD DANE BACK IN TOWN. TOWN HIDES ITS CHIPS.',
    'I looked at my cards once. In 1999. Did not help.',
  ),
  'lars-foldsen': (
    '“NEVER FOLDS” FOLDS A DECKCHAIR. EXPERTS SHAKEN.',
    'My laundry has been on that chair since March. I never fold.',
  ),
  'freja-riverdal': (
    'SHE BLUFFED WITH A SANDWICH. IT WORKED.',
    'It was not a tell. It was herring.',
  ),
  'wayne-checkman': (
    'ZAMBONI CLEANS OUT TABLE, THEN DOES THE FLOOR.',
    'Checked my whole life. Will check again tonight.',
  ),
  'jean-guy-allain': (
    'TIMBER! LUMBERJACK ALL IN WITH JACK-THREE.',
    'If a man goes all in in the forest and nobody calls, did he win?',
  ),
  'sadie-raisemore': (
    '“SORRY,” SAYS SADIE, AND TAKES EVERYTHING.',
    'Sorry. Raise. Sorry.',
  ),
  'tex-holden': (
    '“THEY NAMED A GAME AFTER ME,” CLAIMS MAN IN HAT.',
    'Everybody in this town plays Texas Holden. I don’t see a dime.',
  ),
  'hank-tilton': (
    'THE TANK THINKS FOR 40 MINUTES. ORDERS COFFEE.',
    'I need a minute.',
  ),
  'mae-callaway': (
    'RIVERBOAT MAE SEEN ON THE HUDSON. SHE WON THE BOAT.',
    'Won the boat. Lost the boat. Kept the river.',
  ),
  'jussi-pottinen': (
    'FINN LANDS AT JFK IN A TOWEL. IT IS SNOWING.',
    'Warm here. Had to take off the hat.',
  ),
  'aki-flopponen': (
    'ICEMAN SMILES. PHOTO COULD NOT BE CONFIRMED.',
    'This is my happy face.',
  ),
  'aino-riverinen': (
    'AINO: “NO COMMENT.” WE HAD ASKED THE TIME.',
    'No.',
  ),
  'erik-flopstrom': (
    'VIKING ROWS TO BROOKLYN. GETS A PARKING TICKET.',
    'Four weeks at sea. Forty dollars for parking.',
  ),
  'bjorn-bluffqvist': (
    'FULL HOUSE ARRIVES FLAT. ONE CARD MISSING.',
    'Built this stack myself. One piece left over. Do not touch it.',
  ),
  'astrid-riverlund': (
    'ASTRID TAKES IT ALL. LEAVES THE PRETZELS.',
    'I left the pretzels. I am not a monster.',
  ),
  'thor-blindheim': (
    'THE HAMMER DROPS. TABLE TO BE REPLACED.',
    'Seven-deuce. Every time. Look at the name.',
  ),
  'odd-fjordsen': (
    'ODDS ON ODD: EVEN. BOOKIES CONFUSED.',
    'My parents had a sense of humour. I have a mortgage.',
  ),
  'ingrid-nordpott': (
    'SHE PLAYS BLINDFOLDED. SHE PARKED THAT WAY TOO.',
    'Have not seen my cards. Have not seen my car.',
  ),
  'nigel-smallblind': (
    'NIGEL ORDERS CHIPS, GETS CHIPS, SENDS THEM BACK.',
    'These are not the chips I ordered.',
  ),
  'archibald-foldsworth': (
    '“I KNEW THIS GAME WHEN IT WAS A GENTLEMAN,” SAYS ARCHIBALD.',
    'Whom do I tip for this?',
  ),
  'penny-potts': (
    'PENNY BETS A PENNY. WINS A PENNY. BUYS THE BAR.',
    'Look after the pennies. Seriously. They keep calling me.',
  ),
  'paddy-mcraise': (
    'LUCKIEST MAN ALIVE LOSES WALLET. FINDS TWO.',
    'Missed my flight. Won the next plane.',
  ),
  'sean-ofold': (
    'THE BARD TELLS A BAD BEAT IN VERSE. BAR CLOSES EARLY.',
    'Roses are red, so are my five. It is a flush. Look alive.',
  ),
  'maeve-ocaller': (
    'MAEVE CALLS. MAEVE ALWAYS CALLS. EVEN HER MOTHER ASKED HER TO STOP.',
    'I call. I have called since 1998. My phone bill has its own flat.',
  ),
  'ruud-van-der-pot': (
    'WINDMILL TALKS WITH BOTH ARMS. THREE TAXIS STOP.',
    'Where I come from the river is above your head.',
  ),
  'joost-van-blinden': (
    'JOOST WINS WITH SIX-NINE. OR NINE-SIX. NOBODY COULD TELL.',
    'It makes sense from here.',
  ),
  'anouk-de-raiser': (
    'TULIP IS BACK, AND SO IS THE BUBBLE.',
    'We invented the bubble. 1637. You are welcome.',
  ),
  'otto-bahn': (
    'NO LIMIT OTTO STOPPED ON BROOKLYN BRIDGE. BY THE TRAFFIC.',
    'What does “slow-playing” mean?',
  ),
  'klaus-von-bluff': (
    'PROFESSOR PROVES HE SHOULD HAVE FOLDED. IT TOOK NINE PAGES.',
    'The maths was right. The cards were wrong.',
  ),
  'nina-stackhaus': (
    '“I HAD 99 OUTS,” SAYS NINA. WE COUNTED FOUR.',
    'Ninety-nine outs and not one of them came down.',
  ),
  'pierre-delariviere': (
    'LE BLUFF CHECKS IN UNDER HIS OWN NAME. NOBODY BELIEVES HIM.',
    'I am not here. Also, I have the ace.',
  ),
  'jean-paul-tapis': (
    'CUSTOMS TAKE BAGUETTE. OWNER GOES ALL IN ANYWAY.',
    'They took the baguette. I have nothing left to lose.',
  ),
  'colette-relance': (
    'OH LÀ LÀ! SHE RAISED. OH LÀ LÀ! AGAIN.',
    'Oh là. Then somebody called. Là.',
  ),
  'marco-rilancio': (
    'HE FOLDED ACES. “THE WATER WAS BOILING.”',
    'Eleven minutes. Not ten. You may deal in the meantime.',
  ),
  'gino-puntatutto': (
    'GINO’S MOTHER: “HE NEVER CALLS.” TRUE. HE RAISES.',
    'Ma, I’m at work.',
  ),
  'chiara-scalareale': (
    'ESPRESSO HAS BEEN AWAKE SINCE THE LIRA.',
    'Somebody here ordered a cappuccino after eleven. I know who.',
  ),
  'juan-carlos-farol': (
    'EL TORO SEES RED. IT WAS A FLUSH.',
    'I saw red. Hearts, it turns out.',
  ),
  'paco-ciegas': (
    'PACO WINS IN HIS SLEEP. WAKES UP TO COUNT IT.',
    'Wake me for the big blind.',
  ),
  'carmen-escalera': (
    'CARMEN MISSES HER STRAIGHT. GETS AN ENCORE.',
    'The elevator is broken. I am good with straights. I took the stairs.',
  ),
  'vasco-da-gamble': (
    'NAVIGATOR LOST IN QUEENS. HAS THREE OF THEM.',
    'Was looking for India. Found three queens. Staying.',
  ),
  'ze-apostado': (
    'ZÉ BROUGHT FISH TO THE TABLE. THERE WAS PLENTY.',
    'There are 1,001 ways to cook cod and one way to play jacks.',
  ),
  'ines-fado': (
    'INÊS SINGS ABOUT THE RIVER. WHOLE BAR FOLDS.',
    'It was the river. It is always the river.',
  ),
  'thiago-blefe': (
    'SAMBA AT TABLE NINE. TABLE NINE NOW IN THE STREET.',
    'My tell is the left hip.',
  ),
  'zeca-apostador': (
    'BROOKLYN OUT OF LIMES. ZECA LANDED AT NOON.',
    'It is medicine. It has fruit in it.',
  ),
  'bruna-trinca': (
    'FEATHERS FOUND IN POT. SPLIT THREE WAYS.',
    'Came in costume. Nobody else did. Their loss.',
  ),
  'rodrigo-tiburon': (
    'SHARK AT CONEY ISLAND! NO, IT’S RODRIGO.',
    'Relax. I only bite fish.',
  ),
  'memo-perezoso': (
    'MEMO STILL TURNING OVER A CARD FROM LAST YEAR.',
    'I… have… (1/9)',
  ),
  'xiomara-arenal': (
    'VOLCANO WARNING FOR AVENUE P. SHE LOST A COIN FLIP.',
    'I am calm. THIS IS ME CALM.',
  ),
  'bruce-riverton': (
    'CROC IN THE SEWERS? NO, THAT’S BRUCE.',
    'You call that a stack?',
  ),
  'kylie-backraise': (
    'SHE RAISED. IT CAME BACK. SHE RAISED.',
    'Threw a chip in. It came back. They always do.',
  ),
  'bazza-stackson': (
    'BARBECUE IN A CELLAR. FIVE FIRE TRUCKS. ALL ATE.',
    'It’s summer where I’m from.',
  ),
  'jonas-blefas': (
    'HE CAME BY BIKE. FROM VILNIUS. THE AIRLINE LOST THE REST.',
    'Brooklyn Bridge in four minutes. With a flat.',
  ),
  'vytas-triukas': (
    'THE HOOP HITS THREE OF A KIND FROM DOWNTOWN.',
    'Nothing but net loss.',
  ),
  'rasa-statyma': (
    'HER FACE HAS SAID NOTHING SINCE 1996.',
    'Forty million years old and still the best thing on this table.',
  ),
  'kenji-orimasu': (
    'KENJI LOSES HAND, WINS MICROPHONE.',
    'I fold. Now, song 4412.',
  ),
  'hiro-orimasen': (
    'WHO SAT IN SEAT SIX? NOBODY SAW.',
    '(this is not a post)',
  ),
  'yuki-zenbu': (
    'LEVEL 99 ASKS WHERE THE SAVE BUTTON IS.',
    'Lost. Loading last save.',
  ),
}

# (paper, over it, the headline, under it), as the night goes on: first the times, then
# somebody has seen something, and at the end all of them are back.
TIMES = [
  ('THE DAILY PEEL', 'TELEVISION', 'TV IS THE NEW MOVIES',
   'A show called 24 has a clock, four pictures at once and the budget of a film. The hero has not been to the bathroom since November.'),
  ('NEW YORK MASH', 'BUSINESS', 'ACCOUNTANT WINS WORLD SERIES OF POKER',
   'Every accountant in America calls in sick on Monday.'),
  ('THE DAILY PEEL', 'CULTURE', 'POKER FILM COMES AND GOES. “NOBODY WILL REMEMBER IT.”',
   'We will remember that you said that.'),
  ('NEW YORK MASH', 'TECHNOLOGY', 'TINY CAMERA SHOWS THEIR CARDS ON TV',
   'Every father in the country: “I would have folded.”'),
]  # fmt: skip
SEEN = [
  ('THE DAILY PEEL', 'EXCLUSIVE', 'SUNGLASSES AT NIGHT: NINE PAIRS LAND AT JFK',
   'All of them said “business”. None of them had a briefcase.'),
  ('NEW YORK MASH', 'CITY', '%s STILL OPEN AT MIDNIGHT' % PUB.upper(),
   '“Busy season,” says the bar. It has four stools, and nobody on them.'),
  ('THE DAILY PEEL', 'CITY', 'WHO ORDERED 400 CHIPS WITHOUT KETCHUP?',
   '%s does not want to talk about it.' % PUB),
]  # fmt: skip
BACK = [
  ('THE DAILY PEEL', 'EXTRA! EXTRA!', 'THEY’RE BACK. NOBODY CARES.',
   'After all these years, together again, on the big stage. The city went to bed.'),
  ('NEW YORK MASH', 'SPORTS', 'LEGENDS REUNITE. CITY ASKS: “WHO?”',
   'The old gang says it is only here to have fun. Nobody had asked.'),
  ('THE DAILY PEEL', 'LATE CITY FINAL', 'BIGGEST GAME IN YEARS TONIGHT. ALSO: SNOW',
   'Snow on pages 2 to 38. The game on page 39, under the crossword.'),
  ('NEW YORK MASH', 'EXCLUSIVE', '“WE’RE JUST HAVING FUN,” SAY PEOPLE WHO OWE EACH OTHER DINNER',
   'Some of those dinners are from last century.'),
]  # fmt: skip

# (who, what), from people who were awake.
VOICES = [
  ('nobody_cares', 'oh no. anyway.'),
  ('taxi_4482', 'Nine people, nine hotels, one pub. I did not ask.'),
  ('poker_dad_62', 'In my day you couldn’t see their cards. You had to GUESS.'),
  ('intern_at_the_peel', 'My editor said to write about the reunion. This is me writing about the reunion.'),
  ('upstairs_ave_p', 'To whoever is shouting “RIVER” under my kitchen: it is one in the morning.'),
  ('one_more_episode', 'Started one episode of 24. It is Thursday now.'),
  ('crossword_guy', '39 down: “they are back”. Six letters. No idea.'),
]  # fmt: skip

# What runs around the tower in the square and along the bottom of the screen, and what is only
# news on the one side of midnight.
ZIPPER = [
  'TV IS AS BIG AS THE MOVIES NOW',
  'EVERYBODY’S COUSIN PLAYS TEXAS HOLD’EM',
  '%s ON AVENUE P DENIES EVERYTHING' % PUB.upper(),
  'WALK IF YOU CAN. TAXI IF YOU CAN’T',
]
AHEAD = [
  'PLEASE DO NOT CALL ANYBODY AT MIDNIGHT: ALL LINES ARE BUSY',
  'POTATO DROPS AT MIDNIGHT. STAND BACK',
]
BEHIND = [
  'ALL LINES ARE STILL BUSY. WRITE A LETTER',
  'THE POTATO HAS LANDED. THE CITY IS FINE',
]


def zipper(is_new_year):
  """The news of the city, in capitals."""
  return ZIPPER + (BEHIND if is_new_year else AHEAD)


def news(part):
  """The papers of this moment. part: how much of the way to the first hand is behind us,
  from 0 to 1."""
  return TIMES if part < 0.4 else TIMES[:2] + SEEN if part < 0.75 else BACK


###############################################################################
# What is on, and for how long
###############################################################################
# at: when it starts. kind: what it is, and key: which one of them. No kind is called an ad:
# some browsers would hide it.
Slot = namedtuple('Slot', 'at seconds kind key')

SQUARE, SPLIT, AD, CLUB, STAR, TALLY, JOKE, PAGE, POST, PAPER, VOICE = KINDS = (
  'square', 'split', 'sale', 'club', 'star', 'tally', 'joke', 'page', 'post', 'paper', 'voice',
)  # fmt: skip
SECONDS = {
  SQUARE: 20, SPLIT: 12, AD: 10, CLUB: 11, STAR: 17, TALLY: 14, JOKE: 14, PAGE: 9, POST: 8, PAPER: 10,
  VOICE: 8,
}  # fmt: skip

# What was sold that winter, and what the clubs of the crew would have looked like in it
# (templates/tv/night/ads.html). There is little of Warcraft, and only once.
ADS = ('phone', 'online', 'video', 'masher', 'musical', 'camera', 'pet', 'player', 'taxi', 'pub')
CLUBS = ('tennis', 'chess', 'open', 'live', 'marathon', 'tennis', 'park', 'warcraft')
# No. 1 of the tennis has ads of their own (control/tv_number_one.py), and paid for this night
# too, and so has the chair at the bar (control/tv_bar.py). The shoes come first.
STARS = ('shoes', 'chaser', 'car', 'closet', 'perfume', 'prints', 'gift')
# Where it is, what everybody has said about coming, in numbers (control/tv_build_up.py), and what
# they bring.
TALLIES = ('field', 'coming', 'bottles', 'tank', 'muck', 'yearbook')
# For the table itself. Each of them says something else every time (control/tv_segments.py).
JOKES = ('fukitol', 'excuses', 'stars', 'lost')
DECKS = {AD: ADS, CLUB: CLUBS, STAR: STARS, TALLY: TALLIES, JOKE: JOKES}
# These are pages of the usual programme (tv_spots.py), and somebody else fills them in.
BORROWED = (STAR, TALLY, JOKE)

# A photo of the evening (control/tv_photos.py), and what it may take the place of. Whoever is at
# the table keeps the jokes.
PHOTO = 'photo'
GIVES_WAY = (AD, CLUB, STAR, TALLY, PAPER, VOICE)

# The order of things. After a page about somebody comes what they have to say about it.
EVE = (
  SQUARE, PAGE, POST, TALLY, CLUB, SQUARE, STAR, AD, PAPER, TALLY, SQUARE, PAGE, POST, AD, VOICE,
)  # fmt: skip
AFTER = (SPLIT, AD, PAGE, POST, TALLY, STAR, CLUB, PAPER, SPLIT, PAGE, POST, TALLY, AD, VOICE)
# And where the cards are, from the button of the host on (Lipis, 2026-12-31: "it's all about
# that night"): nobody there needs a club, only something to laugh about between two hands.
TABLE = (AD, JOKE, PAGE, POST, STAR, JOKE, PAPER, AD, PAGE, POST, JOKE, TALLY, VOICE)


def shuffled(keys, *seed):
  """The same order for everybody who is watching the same night."""
  return sorted(keys, key=lambda key: poker_tv.luck(key, *seed))


def programme(night, opens, midnight, starts, ends, tonight=(), order=None):
  """Everything from one moment to another, second by second and the same for every
  screen, as on any channel. midnight: nothing is on around it but the clubs and the square.
  tonight: the characters who are expected, for the last half. order: another round than
  the usual one."""
  found, dealt, at, n = [], dict.fromkeys(KINDS, 0), opens, 0
  after = midnight + poker_tv.MINUTE
  gang = shuffled(GANG, night)
  awaited = shuffled([key for key in tonight if key in GANG], night, 'late')
  rest = [key for key in gang if key not in awaited]
  # One of them, one of the others, so they last until the first hand.
  late = [key for two in zip_longest(awaited, rest) for key in two if key]
  who, turns = '', {False: 0, True: 0}
  while at < ends:
    if midnight - poker_tv.CLUBS <= at < after:
      at, n = after, 0
      continue
    is_eve = at < midnight
    if is_eve and midnight - poker_tv.CLUBS - at < timedelta(seconds=25):
      kind = SQUARE
    else:
      steps = order or (EVE if is_eve else AFTER)
      kind = steps[n % len(steps)]
    part = (at - after) / max(starts - after, timedelta(seconds=1))
    count = dealt[kind]
    if kind in (PAGE, POST):
      # Whoever the page was about answers it. The last half begins with its own first one.
      if kind == PAGE or not who:
        is_late = part > 0.5
        people = late if is_late else gang
        who = people[turns[is_late] % len(people)]
        turns[is_late] += 1
      key = who
    elif kind == PAPER:
      papers = news(0 if is_eve else part)
      key = papers[count % len(papers)][2]
    elif kind == VOICE:
      key = shuffled([name for name, _said in VOICES], night)[count % len(VOICES)]
    elif kind in DECKS:
      deck = shuffled(ADS, night) if kind == AD else DECKS[kind]
      key = deck[count % len(deck)]
    else:
      key = ''
    seconds = SECONDS[kind]
    found.append(Slot(at, seconds, kind, key))
    dealt[kind] += 1
    at += timedelta(seconds=seconds)
    n += 1
  return found


def with_photos(slots, photos, every=2):
  """The same programme with the photos of the evening in it, one after the other. Each is on for as
  long as what it takes the place of, so nothing else moves. every: at most one in so many of those
  that give way, and fewer when there are only a few photos."""
  every, seen, found = max(every, 5 - len(photos)), 0, []
  for slot in slots:
    if photos and slot.kind in GIVES_WAY:
      seen += 1
      if seen % every == 0:
        slot = slot._replace(kind=PHOTO, key=photos[(seen // every - 1) % len(photos)])
    found.append(slot)
  return found


def paper(headline):
  """The front page with this headline: (paper, over it, the headline, under it)."""
  return next(one for one in TIMES + SEEN + BACK if one[2] == headline)


def said(who):
  """What one of VOICES wrote."""
  return dict(VOICES)[who]
