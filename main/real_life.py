"""The real news on Poures TV (control/tv_real.py): the four Grand Slams, each for as long as it is
on, and nothing else. Lipis, 2026-12-31: "from time to time say actual news.. always with some
always the same watermark or indication it's real life", and as soon as all kinds of them were on:
"put less things from the real life stuff", "We're building our own thing", "Only Grand Slams from
now on, and Magnus because it's the recent one".

Everything else on the channel is about us, or a joke. This is neither, so it has rules of its own:

1. A Grand Slam that is being played, or who has just won one. There is never more than one of them
   on, and on most days of the year there is none.
2. Nothing goes in before it has been read at its source. `url` is that page and `site` is whose it
   is: both are on the screen, and a tap opens it.
3. `head` says what happened and nothing more, as a newspaper would. `line` is ours: it is about
   us, or a joke that nobody can take for a second piece of news.
4. About somebody it says what they did, and nothing else: no injuries, no money, no private life.
5. Nothing gets old on the air. A Grand Slam is on from its first day to its last, by itself, and
   who won it for a week. Take out whatever is over.

They are written by hand, in all five languages. The words are here and not in i18n.py because they
come and go together. Tests in tests/real_life_test.py. No App Engine imports.
"""

import collections
from datetime import date

import clubs

# day: when it happened, or when it begins. until: the last day that it is on. club: whose it is,
# one of clubs.KEYS. place, head, line: {language: text}. site, url: where we read it. big: what one
# reads from the other end of the room, a text or one for each language, or None for the days that
# are left. unit: what that is a number of.
News = collections.namedtuple(
  'News', 'day until club place head line site url big unit', defaults=(None, '')
)


def said(el, en, es, da, ru):
  return {'el': el, 'en': en, 'es': es, 'da': da, 'ru': ru}


# fmt: off
ALL = (
  News(
    date(2026, 12, 30), date(2027, 1, 6), clubs.CHESS, big='10',
    unit=said('φορές', 'times', 'veces', 'gange', 'раз'),
    place=said('Κωνσταντινούπολη', 'Istanbul', 'Estambul', 'Istanbul', 'Стамбул'),
    head=said(
      'Ο Magnus Carlsen πήρε το δέκατο παγκόσμιο στο blitz',
      'Magnus Carlsen wins his tenth World Blitz title',
      'Magnus Carlsen gana su décimo Mundial de blitz',
      'Magnus Carlsen er verdensmester i lynskak for tiende gang',
      'Магнус Карлсен в десятый раз стал чемпионом мира по блицу',
    ),
    line=said(
      'Άλλο ένα χρυσό. Εμείς ψάχνουμε ακόμα το πρώτο.',
      'Yet another gold. We are still looking for our first.',
      'Otro oro más. Nosotros seguimos buscando el primero.',
      'Endnu et guld. Vi leder stadig efter vores første.',
      'Ещё одно золото. А мы всё ищем своё первое.',
    ),
    site='worldchess.com', url='https://worldchess.com/news/carlsen-wins-world-blitz-2026-babysitter',
  ),
  News(
    date(2027, 1, 17), date(2027, 1, 31), clubs.TENNIS,
    place=said('Μελβούρνη', 'Melbourne', 'Melbourne', 'Melbourne', 'Мельбурн'),
    head=said(
      'Παίζεται το Australian Open',
      'The Australian Open is on',
      'Se juega el Open de Australia',
      'Australian Open er i gang',
      'Идёт Australian Open',
    ),
    line=said(
      'Εκεί είναι καλοκαίρι. Εδώ παίζουμε με σκούφο.',
      'It is summer over there. Here we play in a woolly hat.',
      'Allí es verano. Aquí jugamos con gorro.',
      'Dernede er det sommer. Her spiller vi med hue.',
      'Там лето. А мы тут играем в шапке.',
    ),
    site='ausopen.com', url='https://ausopen.com/node/261931',
  ),
  News(
    date(2027, 5, 23), date(2027, 6, 6), clubs.TENNIS,
    place=said('Παρίσι', 'Paris', 'París', 'Paris', 'Париж'),
    head=said(
      'Παίζεται το Roland Garros',
      'Roland Garros is on',
      'Se juega Roland Garros',
      'Roland Garros er i gang',
      'Идёт «Ролан Гаррос»',
    ),
    line=said(
      'Το χώμα φεύγει από τις κάλτσες γύρω στον Σεπτέμβρη.',
      'The clay comes out of your socks around September.',
      'La tierra batida sale de los calcetines allá por septiembre.',
      'Gruset går af sokkerne engang i september.',
      'Грунт отстирывается от носков где-то к сентябрю.',
    ),
    site='wtatennis.com', url='https://www.wtatennis.com/tournaments/903/roland-garros/2027',
  ),
  News(
    date(2027, 6, 28), date(2027, 7, 11), clubs.TENNIS,
    place=said('Λονδίνο', 'London', 'Londres', 'London', 'Лондон'),
    head=said(
      'Παίζεται το Wimbledon',
      'Wimbledon is on',
      'Se juega Wimbledon',
      'Wimbledon er i gang',
      'Идёт Уимблдон',
    ),
    line=said(
      'Όλοι στα λευκά. Τα δικά μας ήταν λευκά κάποτε.',
      'Everybody in white. Ours was white once.',
      'Todos de blanco. Lo nuestro fue blanco alguna vez.',
      'Alle er i hvidt. Vores tøj var hvidt engang.',
      'Все в белом. Наше когда-то тоже было белым.',
    ),
    site='lta.org.uk', url='https://www.lta.org.uk/fan-zone/wimbledon-championships/news/what-is-the-schedule-for-wimbledon-2027',
  ),
  News(
    date(2027, 8, 29), date(2027, 9, 12), clubs.TENNIS,
    place=said(*['Flushing Meadows'] * 4, 'Флашинг-Медоуз'),
    head=said(
      'Παίζεται το US Open',
      'The US Open is on',
      'Se juega el US Open',
      'US Open er i gang',
      'Идёт US Open',
    ),
    line=said(
      'Παίζουν μέχρι αργά. Εμείς μέχρι να κλείσουν τα φώτα.',
      'They play until late. We play until somebody turns off the lights.',
      'Juegan hasta las tantas. Nosotros, hasta que nos apagan la luz.',
      'De spiller til langt ud på natten. Vi spiller, til nogen slukker lyset.',
      'Они играют до ночи. Мы играем, пока не выключат свет.',
    ),
    site='wtatennis.com', url='https://www.wtatennis.com/tournaments/905/us-open/2027',
  ),
)
# fmt: on


def on_air(today):
  """The one that is on today, or None."""
  return next((one for one in ALL if one.day <= today <= one.until), None)
