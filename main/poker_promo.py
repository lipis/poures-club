"""What Poures TV says about a night of the Poker club that is still ahead
(control/tv_reunion.py), the way the World Series of Poker goes on about a final table: what
time it is, who might sit down, what they post about it and what the papers have heard. And what
people say of the places where the club plays, on any day (control/tv_houses.py).

All of it is about the characters (poker_cast.py), who are nobody of us, and every one of them
has something to say. These are jokes and no answers: nobody looked up who is coming before
writing one. The city speaks English, so nothing here goes through i18n: why it is on is under
the screen, in the language of the page.

A new line is one more line here. Plain module: no App Engine imports."""

from collections import namedtuple
from datetime import timedelta

# What each of them writes on Chipper about tonight.
CHIRPS = {
  'mads-allinsen': 'Is there a game tonight? I have already raised.',
  'lars-foldsen': 'They ask if I come tonight. I never fold. I also never answer.',
  'freja-riverdal': 'If there is a game tonight, I know nothing. I also bought a lot of herring.',
  'wayne-checkman': 'Tonight? Check.',
  'jean-guy-allain': 'I heard there is a table. I brought a tree, in case there isn’t.',
  'sadie-raisemore': 'Sorry, what table? Sorry. What time? Sorry.',
  'tex-holden': 'Big game tonight. I’d be offended if it wasn’t about me.',
  'hank-tilton': 'Am I coming tonight? Give me 40 minutes.',
  'mae-callaway': 'The river is on my way. Everything is on my way.',
  'jussi-pottinen': 'Is there a sauna at the table? Asking before I say anything.',
  'aki-flopponen': 'Very excited about tonight. See my face.',
  'aino-riverinen': 'Maybe.',
  'erik-flopstrom': 'Rowing. Cannot talk. Might be a coincidence.',
  'bjorn-bluffqvist': 'The table comes flat. I know a man. I am the man.',
  'astrid-riverlund': 'Nobody said there would be pretzels tonight. So I ask.',
  'thor-blindheim': 'Is the table solid oak? No reason.',
  'odd-fjordsen': 'Chances that I sit down tonight: Odd.',
  'ingrid-nordpott': 'I don’t see myself there. I don’t see anything.',
  'nigel-smallblind': 'Will there be vinegar? This decides it.',
  'archibald-foldsworth': 'One does not “show up”. One arrives. Perhaps.',
  'penny-potts': 'A penny for whoever guesses if I’m in. That is the whole budget.',
  'paddy-mcraise': 'Flipped a coin about tonight. It landed on its side.',
  'sean-ofold': 'To sit or not to sit. That one was taken. I’ll think of another.',
  'maeve-ocaller': 'Called to ask about tonight. Called again. Nobody answers, nobody folds.',
  'ruud-van-der-pot': 'Depends on the wind.',
  'joost-van-blinden': 'It starts at 00:10? My watch may be upside down.',
  'anouk-de-raiser': 'A table that everybody wants. We had that with tulips.',
  'otto-bahn': 'One in the morning. From Stuttgart that is two songs.',
  'klaus-von-bluff': 'I have calculated the chance that I come tonight. I disagree with it.',
  'nina-stackhaus': '99 reasons to stay home. One just popped.',
  'pierre-delariviere': 'I am not coming. I am bluffing. I am bluffing about that.',
  'jean-paul-tapis': 'All in or all out. I decide after the bread.',
  'colette-relance': 'Tonight? Oh là là. That is not a yes. That is an oh là là.',
  'marco-rilancio': 'One in the morning is when you drain the pasta. We will see.',
  'gino-puntatutto': 'Ma says I can’t go. Ma also says bring a jacket.',
  'chiara-scalareale': 'One in the morning? That is the middle of my day.',
  'juan-carlos-farol': 'Somebody waved something red at me. I’m thinking.',
  'paco-ciegas': 'Wake me at five to one. Or don’t.',
  'carmen-escalera': 'If there is a stage, I come. If there is a table, that is a stage.',
  'vasco-da-gamble': 'Looking for Avenue P. Have found Brazil.',
  'ze-apostado': 'Is it bring your own cod?',
  'ines-fado': 'I wrote a song about tonight. It ends badly. They all do.',
  'thiago-blefe': 'My hips say yes. I have no comment.',
  'zeca-apostador': 'The doctor said limes. The doctor is thirsty too.',
  'bruna-trinca': 'What does one wear to a table that doesn’t exist? Feathers.',
  'rodrigo-tiburon': 'I can smell a game from four miles. I smell one.',
  'memo-perezoso': 'I… will… think… about… it… (1/14)',
  'xiomara-arenal': 'I AM RELAXED ABOUT TONIGHT. WHO SAYS I’M NOT RELAXED.',
  'bruce-riverton': 'That’s not a table. THIS is a table.',
  'kylie-backraise': 'Said no to tonight. It came back.',
  'bazza-stackson': 'If I come, I bring the grill. If I don’t, I send it.',
  'jonas-blefas': 'Can I bring the bike in? Think before you answer.',
  'vytas-triukas': 'I’m two metres ten. Is it a low table?',
  'rasa-statyma': 'No comment. Since 1996.',
  'kenji-orimasu': 'Does the table have a microphone?',
  'hiro-orimasen': '(you did not see this)',
  'yuki-zenbu': 'Side quest tonight, 01:00. Recommended level: 99.',
}

# What anybody could have been seen doing, before a game like that.
RUMOURS = (
  'Seen near a taxi. Told the driver nothing.',
  'Says no. Packed a visor.',
  'Mother says no. Eyebrow says yes.',
  'Has been shuffling a sandwich since noon.',
  'Asked for the way to Avenue P. “For a friend.”',
  'Told everybody “early night”. Ordered three coffees.',
  'Claims to be retired. Since lunch.',
  'Practised a poker face on the cat. The cat called.',
  'Sunglasses on. It is dark.',
  'Sold the watch. Bought it back.',
  'Went out for milk. In a tuxedo.',
  'Phone is off. Both of them.',
  'Said “just one hand”. Said it in 2004 too.',
  'Has not blinked since breakfast.',
  'Left a note: “Back soon.” The note is from 2006.',
)

# (what is in the picture, what they wrote under it), on Instagratin.
SELFIES = (
  ('mirror', 'Felt cute. Might fold later.'),
  ('mirror', 'New glasses. Can’t see a thing. Perfect.'),
  ('mirror', 'Outfit check. Check. Raise.'),
  ('sofa', 'Just a quiet night in. #definitelynotpoker'),
  ('sofa', 'Pyjamas on. Shoes also on. No reason.'),
  ('cards', 'Found these under the sofa.'),
  ('cards', 'My good side. Both cards of it.'),
  ('taxi', 'This taxi? It’s going home. Everybody’s home.'),
  ('taxi', '“Avenue P,” I said. He said nothing. Good man.'),
  ('snow', 'Nobody tag me tonight.'),
  ('snow', 'Out for some air. For about seven hours.'),
)

# What has been written about a place that is open (control/tv_houses.py), and by whom.
REVIEWS = (
  ('Came for one hand. What day is it?', 'A TAXI DRIVER'),
  ('Lost everything. Lovely lamp.', 'A MAN IN A COAT'),
  ('I heard nothing. All night. Every night.', 'THE NEIGHBOUR UPSTAIRS'),
  ('I have seen things in there. Mostly flushes.', 'A PLUMBER'),
  ('They said all in. I was only in for the pizza.', 'THE DELIVERY GUY'),
  ('Asked for the bathroom. Got raised.', 'A TOURIST'),
  ('Five stars. One of them fell off the sign.', 'THE HEALTH INSPECTOR'),
  ('I tell everybody that it’s a book club.', 'SOMEBODY’S COUSIN'),
  ('Warm chair, cold deck.', 'NEW YORK MASH'),
  ('There is no poker here, officer.', 'EVERYBODY AT THE TABLE'),
)

# And what has been seen at the ones that nobody has opened yet.
RUINS = (
  'The pigeons upstairs have a full house.',
  'The rats play on Tuesdays. The buy‑in is cheese.',
  'The postman folded in 2004.',
  'Nobody home. Somebody checked.',
  'One chair, and it isn’t talking.',
  'The ghost is waiting for a better table.',
  'No lights, no chips, no bell. It has character.',
  'The raccoon says that it was like this when it came.',
  'The bank had a look at it, and mucked.',
)

# (paper, over it, the headline, under it).
PAPERS = (
  ('THE DAILY PEEL', 'EXTRA! EXTRA!', 'TABLE FOUND UNDER PUB. PUB SURPRISED.',
   '“We thought it was a low ceiling,” says the bar.'),
  ('NEW YORK MASH', 'EXCLUSIVE', 'WHO IS IN? WE ASKED EVERYBODY. THEY ALL BLINKED.',
   'They all said “no comment”. In nineteen languages.'),
  ('THE DAILY PEEL', 'WEATHER', 'TONIGHT: CHANCE OF A FLUSH',
   'Snow on the streets, sweat on the felt. Sunglasses advised after dark.'),
  ('NEW YORK MASH', 'BUSINESS', 'CITY OUT OF VISORS',
   'Shops blame “some kind of family gathering”.'),
  ('THE DAILY PEEL', 'TRANSPORT', 'TAXIS AVOID AVENUE P AFTER MIDNIGHT. “TOO MANY CHIPS.”',
   '“They tip in chips,” says a driver. “I have four thousand. I cannot buy a sandwich.”'),
  ('NEW YORK MASH', 'HEALTH', 'DOCTORS: ONE IN THE MORNING IS “A FINE TIME TO SIT DOWN”',
   'The doctor had a visor on.'),
  ('NEW YORK MASH', 'SPORTS', 'PSOP 2026 BEGINS IN 2027. NOBODY ASKS QUESTIONS.',
   '“It was 2026 when we started shuffling,” says a man with two watches.'),
  ('THE DAILY PEEL', 'EXCLUSIVE', 'WHAT DOES PSOP STAND FOR? “IT DOESN’T. IT SITS.”',
   'The potato in the logo had no comment. It never takes the glasses off.'),
  ('THE DAILY PEEL', 'SPORTS', 'BIGGEST GAME OF THE YEAR TONIGHT. IT IS ALSO THE FIRST.',
   'It starts at one in the morning on the first of January. We checked.'),
  ('NEW YORK MASH', 'CULTURE', '“LAST HAND,” THEY SAID IN 2006',
   'Some of them are still playing it.'),
)  # fmt: skip

# A line of the schedule. at: when, a datetime. big: the one that everybody comes for.
Hour = namedtuple('Hour', 'at what note big')


def hours(midnight, starts, opens=None):
  """What is on tonight, and what always comes after it. opens: when it begins on TV, for
  whoever has it on theirs."""
  after = lambda **more: starts + timedelta(**more)
  first = [Hour(opens, 'LIVE FROM NEW YORK', 'On Poures TV', False)] if opens else []
  return first + [
    Hour(midnight, 'THE YEAR GOES ALL IN', 'Everybody calls', False),
    Hour(starts, 'SHUFFLE UP AND DEAL', 'Sit down', True),
    Hour(after(hours=3), 'LAST HAND', 'They mean it', False),
    Hour(after(hours=3, minutes=20), 'THE REAL LAST HAND', 'Now they mean it', False),
    Hour(after(hours=5), 'OK, ONE MORE', 'Somebody makes eggs', False),
  ]
