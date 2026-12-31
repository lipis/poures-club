"""The real news on Poures TV (control/tv_real.py): what happened out there, in what our clubs do
and in the rest of the world. Lipis, 2026-12-31: "from time to time say actual news.. always with
some always the same watermark or indication it's real life", "from similar areas depending on the
club or global events".

Everything else on the channel is about us, or a joke. This is neither, so it has rules of its own:

1. Nothing goes in before it has been read at its source. `url` is that page and `site` is whose it
   is: both are on the screen, and a tap opens it.
2. `head` says what happened and nothing more, as a newspaper would. `line` is ours: it is about
   us, or a joke that nobody can take for a second piece of news.
3. Results, records, and what is coming. Nobody's private life, no injury, no death, no politics,
   no money. About somebody it says what they did, and nothing else.
4. Nothing gets old on the air. `until` is the last day that it is on: about a month for a result,
   the end of the holidays for what made the year, and the day before for what is coming.

To add one, write it here, in all five languages. The words are here and not in i18n.py because
they come and go together. Take out whatever is over. Tests in tests/real_life_test.py. No App
Engine imports.
"""

import collections
from datetime import date

import clubs

LANGUAGES = ('el', 'en', 'es', 'da', 'ru')
SUBJECTS = {'club': None, 'unit': ''}
NEW = 2  # days that something is news before anything else

# key: its own for ever, because a browser remembers which ones it has had. day: when it happened,
# or when it will. until: the last day that it is on. head, line, place: {language: text}. site,
# url: where we read it. big: what one reads from the other end of the room: a text, a number for
# i18n.format_number(), or None for the days that are left. unit: what that is a number of, one
# text or one for each language. club: one of clubs.KEYS, or None for the rest of the world.
News = collections.namedtuple('News', 'key day until place big head line site url unit club')


def news(key, day, until, **about):
  return News(key, day, until, **{**SUBJECTS, **about})


def said(el, en, es, da, ru):
  return {'el': el, 'en': en, 'es': es, 'da': da, 'ru': ru}


HOLIDAYS = date(2027, 1, 7)  # what made the year is on until they end, as everything of theirs is

# fmt: off
ALL = (
  # Chess ---------------------------------------------------------------------
  news(
    'carlsen-blitz', date(2026, 12, 30), date(2027, 1, 31), club=clubs.CHESS, big='10',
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
  news(
    'world-rapid', date(2026, 12, 28), date(2027, 1, 31), club=clubs.CHESS, big='½',
    place=said('Κωνσταντινούπολη', 'Istanbul', 'Estambul', 'Istanbul', 'Стамбул'),
    head=said(
      'Ο Pranav Venkatesh πήρε το παγκόσμιο στο rapid για μισό βαθμό',
      'Pranav Venkatesh wins the World Rapid by half a point',
      'Pranav Venkatesh gana el Mundial de rápidas por medio punto',
      'Pranav Venkatesh vinder VM i hurtigskak med et halvt point',
      'Пранав Венкатеш стал чемпионом мира по рапиду, обойдя всех на пол-очка',
    ),
    line=said(
      'Δεύτερος ο Carlsen. Συμβαίνει και στους καλύτερους.',
      'Carlsen came second. It happens to the best.',
      'Carlsen quedó segundo. Les pasa hasta a los mejores.',
      'Carlsen blev nummer to. Det sker for de bedste.',
      'Карлсен второй. Бывает и с лучшими.',
    ),
    site='chessbase.com', url='https://en.chessbase.com/post/world-rapid-blitz-2026-open-3',
  ),
  news(
    'world-champion', date(2026, 12, 10), date(2027, 1, 31), club=clubs.CHESS,
    big=said('19ος', '19th', '19.º', 'Nr. 19', '19-й'),
    place=said('Γενεύη', 'Geneva', 'Ginebra', 'Genève', 'Женева'),
    head=said(
      'Ο Javokhir Sindarov είναι ο νέος παγκόσμιος πρωταθλητής στο σκάκι',
      'Javokhir Sindarov is the new World Chess Champion',
      'Javokhir Sindarov es el nuevo campeón del mundo de ajedrez',
      'Javokhir Sindarov er den nye verdensmester i skak',
      'Жавохир Синдаров стал новым чемпионом мира по шахматам',
    ),
    line=said(
      'Στα είκοσι ένα του. Εμείς τότε μαθαίναμε το ροκέ.',
      'At twenty-one. At that age we were learning how to castle.',
      'Con veintiún años. A esa edad nosotros aprendíamos a enrocar.',
      'Som 21-årig. I den alder lærte vi at rokere.',
      'В двадцать один год. Мы в этом возрасте учились рокировке.',
    ),
    site='chess.com', url='https://www.chess.com/news/view/2026-fide-world-chess-championship-game-13',
  ),
  # Tennis --------------------------------------------------------------------
  news(
    'davis-cup', date(2026, 11, 29), date(2027, 1, 15), club=clubs.TENNIS, big='4',
    unit=said('στη σειρά', 'in a row', 'seguidas', 'i træk', 'подряд'),
    place=said('Μπολόνια', 'Bologna', 'Bolonia', 'Bologna', 'Болонья'),
    head=said(
      'Η Ιταλία πήρε το Davis Cup για τέταρτη συνεχή χρονιά',
      'Italy wins the Davis Cup for the fourth year in a row',
      'Italia gana la Copa Davis por cuarto año seguido',
      'Italien vinder Davis Cup for fjerde år i træk',
      'Италия четвёртый год подряд выиграла Кубок Дэвиса',
    ),
    line=said(
      'Το έκρινε το διπλό. Εμείς διπλό δεν παίζουμε, αλλιώς θα βλέπατε.',
      'The doubles decided it. We don’t play doubles, or you would have seen.',
      'Lo decidió el dobles. Nosotros no jugamos dobles, que si no…',
      'Doublen afgjorde det. Vi spiller ikke double, ellers skulle I bare se.',
      'Всё решила пара. Мы пары не играем, а то бы вы увидели.',
    ),
    site='aljazeera.com', url='https://www.aljazeera.com/sports/2026/11/30/musetti-guides-italy-past-alcarazs-spain-to-fourth-straight-davis-cup-win',
  ),
  news(
    'atp-finals', date(2026, 11, 22), date(2027, 1, 15), club=clubs.TENNIS, big='6–2\u20027–6',
    place=said('Τορίνο', 'Turin', 'Turín', 'Torino', 'Турин'),
    head=said(
      'Ο Carlos Alcaraz πήρε τα πρώτα του ATP Finals',
      'Carlos Alcaraz wins his first ATP Finals',
      'Carlos Alcaraz gana sus primeras ATP Finals',
      'Carlos Alcaraz vinder ATP Finals for første gang',
      'Карлос Алькарас впервые выиграл Итоговый турнир ATP',
    ),
    line=said(
      'Finals έχουμε κι εμείς, με καλύτερες θέσεις.',
      'We have Finals too, with better seats.',
      'Nosotros también tenemos Finals, y con mejores asientos.',
      'Vi har også Finals, og med bedre pladser.',
      'У нас тоже есть Finals, и места там лучше.',
    ),
    site='nittoatpfinals.com', url='https://www.nittoatpfinals.com/en/news/alcaraz-zverev-nitto-atp-finals-2026-sunday',
  ),
  news(
    'united-cup', date(2027, 1, 2), date(2027, 1, 1), club=clubs.TENNIS, big=None,
    place=said('Σίδνεϊ', 'Sydney', 'Sídney', 'Sydney', 'Сидней'),
    head=said(
      'Η Ελλάδα αρχίζει το United Cup με την Τσεχία',
      'Greece opens its United Cup against Czechia',
      'Grecia debuta en la United Cup contra Chequia',
      'Grækenland åbner United Cup mod Tjekkiet',
      'Греция начинает United Cup матчем с Чехией',
    ),
    line=said(
      'Στις 8:30 το πρωί, ώρα Ελλάδας. Ξυπνητήρι ή ξενύχτι.',
      'At 8:30 in the morning in Greece. An alarm clock or an all-nighter.',
      'A las 8:30 de la mañana en Grecia. Despertador o noche en vela.',
      'Klokken 8.30 om morgenen i Grækenland. Vækkeur eller ingen søvn.',
      'В 8:30 утра по Греции. Или будильник, или не ложиться.',
    ),
    site='greekcitytimes.com', url='https://greekcitytimes.com/2026/12/30/team-greece-united-cup-2027/',
  ),
  news(
    'australian-open', date(2027, 1, 17), date(2027, 1, 16), club=clubs.TENNIS, big=None,
    place=said('Μελβούρνη', 'Melbourne', 'Melbourne', 'Melbourne', 'Мельбурн'),
    head=said(
      'Αρχίζει το Australian Open',
      'The Australian Open begins',
      'Empieza el Open de Australia',
      'Australian Open begynder',
      'Начинается Australian Open',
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
  # Running and cycling ---------------------------------------------------------
  news(
    'under-two', date(2026, 4, 26), HOLIDAYS, club=clubs.MARATHON, big='1:59:30',
    place=said('Λονδίνο', 'London', 'Londres', 'London', 'Лондон'),
    head=said(
      'Ο Sabastian Sawe έτρεξε τον πρώτο επίσημο μαραθώνιο κάτω από δύο ώρες',
      'Sabastian Sawe runs the first official marathon under two hours',
      'Sabastian Sawe corre el primer maratón oficial en menos de dos horas',
      'Sabastian Sawe løber det første officielle maraton under to timer',
      'Себастьян Саве первым официально пробежал марафон быстрее двух часов',
    ),
    line=said(
      'Αν ξεκινούσαμε μαζί, θα ήμασταν ακόμα κάπου στα μισά.',
      'Had we started together, we would still be somewhere halfway.',
      'De haber salido juntos, aún iríamos por la mitad.',
      'Var vi startet sammen, var vi først nået cirka halvvejs.',
      'Стартуй мы вместе, мы были бы ещё где-то на полпути.',
    ),
    site='worldathletics.org', url='https://worldathletics.org/news/report/sawe-two-hour-assefa-world-record-london-marathon',
  ),
  news(
    'athens-marathon', date(2026, 11, 8), date(2027, 1, 31), club=clubs.MARATHON, big='2:10:03',
    place=said('Αθήνα', 'Athens', 'Atenas', 'Athen', 'Афины'),
    head=said(
      'Ρεκόρ διαδρομής στον Μαραθώνιο της Αθήνας από τον Αιθίοπα Taferi',
      'Ethiopia’s Taferi sets a course record at the Athens Marathon',
      'El etíope Taferi bate el récord del Maratón de Atenas',
      'Etiopiens Taferi sætter løbsrekord ved Athen Marathon',
      'Эфиоп Тафери установил рекорд трассы Афинского марафона',
    ),
    line=said(
      'Και η ανηφόρα ήταν κανονικά στη θέση της.',
      'And the hill was in its usual place.',
      'Y la cuesta seguía en su sitio.',
      'Og bakken lå, hvor den plejer.',
      'И подъём был на своём обычном месте.',
    ),
    site='greekreporter.com', url='https://greekreporter.com/2026/11/08/athens-marathon-taferi-course-record/',
  ),
  news(
    'fifth-tour', date(2026, 7, 26), HOLIDAYS, club=clubs.CYCLING, big='5',
    unit=said('Tours', 'Tours', 'Tours', 'Tours', 'побед'),
    place=said('Παρίσι', 'Paris', 'París', 'Paris', 'Париж'),
    head=said(
      'Πέμπτο Tour de France για τον Tadej Pogačar. Κανείς δεν έχει περισσότερα',
      'A fifth Tour de France for Tadej Pogačar. Nobody has more',
      'Quinto Tour de Francia para Tadej Pogačar. Nadie tiene más',
      'Femte Tour de France til Tadej Pogačar. Ingen har flere',
      'Пятый «Тур де Франс» Тадея Погачара. Больше нет ни у кого',
    ),
    line=said(
      'Εμείς μετράμε στάσεις για καφέ.',
      'We count coffee stops.',
      'Nosotros contamos las paradas para el café.',
      'Vi tæller kaffepauser.',
      'Мы считаем остановки на кофе.',
    ),
    site='supersport.com', url='https://supersport.com/hereforher/news/807281a1-e778-43f9-aa70-1698151caf93/pogacar-wins-record-equalling-fifth-tour-de-france',
  ),
  news(
    'tour-2027', date(2027, 7, 2), date(2027, 7, 1), club=clubs.CYCLING, big=None,
    place=said('Εδιμβούργο', 'Edinburgh', 'Edimburgo', 'Edinburgh', 'Эдинбург'),
    head=said(
      'Το Tour de France ξεκινάει από τη Σκωτία',
      'The Tour de France starts in Scotland',
      'El Tour de Francia sale de Escocia',
      'Tour de France starter i Skotland',
      '«Тур де Франс» стартует в Шотландии',
    ),
    line=said(
      'Πάρε αδιάβροχο.',
      'Bring a raincoat.',
      'Llévate un chubasquero.',
      'Husk regnjakken.',
      'Возьми дождевик.',
    ),
    site='cyclingweekly.com', url='https://www.cyclingweekly.com/racing/tour-de-france-2027-route-revealed',
  ),
  news(
    'utmb', date(2026, 8, 29), HOLIDAYS, club=clubs.TRAILS, big=174,
    unit=said('km', 'km', 'km', 'km', 'км'),
    place=said('Chamonix', 'Chamonix', 'Chamonix', 'Chamonix', 'Шамони'),
    head=said(
      'Ο Ben Dhiman κέρδισε το UTMB σε 18 ώρες και 16 λεπτά',
      'Ben Dhiman wins UTMB in 18 hours and 16 minutes',
      'Ben Dhiman gana el UTMB en 18 horas y 16 minutos',
      'Ben Dhiman vinder UTMB på 18 timer og 16 minutter',
      'Бен Диман выиграл UTMB за 18 часов 16 минут',
    ),
    line=said(
      'Όλο τον γύρο του Mont Blanc. Εμείς σταματάμε για φωτογραφίες.',
      'All the way around Mont Blanc. We stop to take pictures.',
      'La vuelta entera al Mont Blanc. Nosotros paramos a hacer fotos.',
      'Hele vejen rundt om Mont Blanc. Vi standser for at tage billeder.',
      'Вокруг всего Монблана. А мы останавливаемся пофотографировать.',
    ),
    site='run247.com', url='https://run247.com/running-news/trail/utmb-2026-results-report-men',
  ),
  # The rest of the clubs --------------------------------------------------------
  news(
    'paradise', date(2026, 12, 17), date(2027, 1, 31), club=clubs.POKER, big=2033,
    unit=said('συμμετοχές', 'entries', 'entradas', 'tilmeldinger', 'входа'),
    place=said('Μπαχάμες', 'Bahamas', 'Bahamas', 'Bahamas', 'Багамы'),
    head=said(
      'Ο Alex Foxen κέρδισε το Super Main Event του WSOP Paradise',
      'Alex Foxen wins the Super Main Event of WSOP Paradise',
      'Alex Foxen gana el Super Main Event del WSOP Paradise',
      'Alex Foxen vinder Super Main Event ved WSOP Paradise',
      'Алекс Фоксен выиграл Super Main Event на WSOP Paradise',
    ),
    line=said(
      'Κάποιος έπρεπε να κερδίσει. Πάλι όχι εμείς.',
      'Somebody had to win. Not us, again.',
      'Alguien tenía que ganar. Otra vez no fuimos nosotros.',
      'Nogen skulle jo vinde. Heller ikke os denne gang.',
      'Кто-то должен был выиграть. Опять не мы.',
    ),
    site='wsop.com', url='https://www.wsop.com/news/alex-foxen-captures-8-m-super-main-event-and-poy-crown/',
  ),
  news(
    'oktoberfest', date(2026, 10, 4), HOLIDAYS, club=clubs.BULLDOGS,
    big=said('6,7', '6.7', '6,7', '6,7', '6,7'),
    unit=said('εκ. λίτρα', 'million litres', 'millones de litros', 'mio. liter', 'млн литров'),
    place=said('Μόναχο', 'Munich', 'Múnich', 'München', 'Мюнхен'),
    head=said(
      'Τόση μπίρα ήπιαν στο Oktoberfest του 2026',
      'That is how much beer they drank at Oktoberfest 2026',
      'Esa es la cerveza que se bebió en el Oktoberfest de 2026',
      'Så meget øl drak de til Oktoberfest i 2026',
      'Столько пива выпили на Октоберфесте 2026 года',
    ),
    line=said(
      'Κάποιος ξέχασε εκεί ένα ακορντεόν. Εμείς ξεχνάμε μόνο ομπρέλες.',
      'Somebody left an accordion behind. We only ever leave umbrellas.',
      'Alguien se dejó allí un acordeón. Nosotros solo nos dejamos paraguas.',
      'Nogen glemte en harmonika. Vi glemmer kun paraplyer.',
      'Кто-то забыл там аккордеон. Мы забываем только зонты.',
    ),
    site='oktoberfest.de', url='https://www.oktoberfest.de/en/magazin/oktoberfest-news/vorlaeufiger-schlussbericht-2026',
  ),
  news(
    'full-marks', date(2026, 7, 20), HOLIDAYS, club=clubs.AGENTS, big='42/42',
    place=said('Σανγκάη', 'Shanghai', 'Shanghái', 'Shanghai', 'Шанхай'),
    head=said(
      'Επτά μαθητές έγραψαν άριστα στην Ολυμπιάδα Μαθηματικών. Δύο AI λένε το ίδιο',
      'Seven students get full marks at the Maths Olympiad. Two AIs say they did too',
      'Siete estudiantes logran la nota máxima en la Olimpiada de Matemáticas. Dos IA dicen que ellas también',
      'Syv elever får fuldt hus ved Matematikolympiaden. To AI’er siger, at det gjorde de også',
      'Семь школьников получили высший балл на олимпиаде по математике. Два ИИ говорят, что и они',
    ),
    line=said(
      'Η απάντηση ήταν πάντα 42.',
      'The answer has always been 42.',
      'La respuesta siempre ha sido 42.',
      'Svaret har altid været 42.',
      'Ответ всегда был 42.',
    ),
    site='malaymail.com', url='https://www.malaymail.com/amp/news/tech-gadgets/2026/07/23/huawei-xiaohongshu-ai-storm-olympiad-join-maths-elite-with-perfect-100pc-score/228720',
  ),
  # The rest of the world --------------------------------------------------------
  news(
    'already-2027', date(2026, 12, 31), date(2026, 12, 31), big='2027',
    place=said('Κιριμπάτι', 'Kiribati', 'Kiribati', 'Kiribati', 'Кирибати'),
    head=said(
      'Στο Κιριμπάτι είναι ήδη 2027',
      'In Kiribati it is already 2027',
      'En Kiribati ya es 2027',
      'I Kiribati er det allerede 2027',
      'В Кирибати уже 2027 год',
    ),
    line=said(
      'Ξέρουν τι γίνεται του χρόνου. Δεν το λένε.',
      'They know what happens next year. They won’t say.',
      'Saben lo que pasa el año que viene. No lo cuentan.',
      'De ved, hvad der sker næste år. De siger det ikke.',
      'Они знают, что будет в новом году. И молчат.',
    ),
    site='timeanddate.com', url='https://www.timeanddate.com/counters/firstnewyear.html',
  ),
  news(
    'roman', date(2026, 12, 7), date(2027, 1, 31), big='100×',
    unit=said(
      'το πεδίο του Hubble',
      'the view of Hubble',
      'el campo del Hubble',
      'Hubbles synsfelt',
      'поле зрения «Хаббла»',
    ),
    place=said('Διάστημα', 'Space', 'El espacio', 'Rummet', 'Космос'),
    head=said(
      'Το νέο διαστημικό τηλεσκόπιο Roman έδειξε τις πρώτες του εικόνες',
      'The new Roman Space Telescope shows its first pictures',
      'El nuevo telescopio espacial Roman enseña sus primeras imágenes',
      'Det nye rumteleskop Roman viser sine første billeder',
      'Новый космический телескоп «Роман» показал первые снимки',
    ),
    line=said(
      'Αν ήταν άουτ εκείνη η μπάλα, ακόμα δεν το ξέρουμε.',
      'Whether that ball was out, we still don’t know.',
      'Si aquella bola fue mala, seguimos sin saberlo.',
      'Om den bold var ude, ved vi stadig ikke.',
      'Был ли тот мяч в ауте, мы так и не знаем.',
    ),
    site='space.com', url='https://www.space.com/astronomy/nasa-unveils-first-photos-nancy-grace-roman-space-telescope-stunning-images',
  ),
  news(
    'world-cup', date(2026, 7, 19), HOLIDAYS, big='1–0',
    place=said('New Jersey', 'New Jersey', 'Nueva Jersey', 'New Jersey', 'Нью-Джерси'),
    head=said(
      'Η Ισπανία κέρδισε την Αργεντινή στην παράταση και πήρε το Μουντιάλ',
      'Spain beats Argentina in extra time and wins the World Cup',
      'España gana a Argentina en la prórroga y se lleva el Mundial',
      'Spanien slår Argentina i forlænget spilletid og vinder VM i fodbold',
      'Испания обыграла Аргентину в дополнительное время и выиграла чемпионат мира по футболу',
    ),
    line=said(
      'Ένα γκολ σε δύο ώρες. Στο τένις θα είχαμε βγάλει τρία σετ.',
      'One goal in two hours. In tennis that would be three sets.',
      'Un gol en dos horas. En tenis habrían sido tres sets.',
      'Et mål på to timer. I tennis havde det været tre sæt.',
      'Один гол за два часа. В теннисе это было бы три сета.',
    ),
    site='npr.org', url='https://www.npr.org/2026/07/19/nx-s1-5899071/spain-2026-world-cup-champion',
  ),
  news(
    'eurovision', date(2026, 5, 16), HOLIDAYS, big='516',
    unit=said('βαθμοί', 'points', 'puntos', 'point', 'баллов'),
    place=said('Βιέννη', 'Vienna', 'Viena', 'Wien', 'Вена'),
    head=said(
      'Η Βουλγαρία πήρε την πρώτη της Eurovision με το «Bangaranga»',
      'Bulgaria wins its first Eurovision with “Bangaranga”',
      'Bulgaria gana su primera Eurovisión con «Bangaranga»',
      'Bulgarien vinder sit første Eurovision med »Bangaranga«',
      'Болгария впервые выиграла «Евровидение» с песней «Bangaranga»',
    ),
    line=said(
      'Συγγνώμη που σου το θυμίσαμε.',
      'Sorry for reminding you.',
      'Perdona que te la recordemos.',
      'Undskyld, at vi minder dig om den.',
      'Прости, что напомнили.',
    ),
    site='rte.ie', url='https://www.rte.ie/entertainment/2026/0516/1573733-bulgaria-wins-eurovision-song-contest-in-vienna/',
  ),
  news(
    'artemis', date(2026, 4, 10), HOLIDAYS, big=406771,
    unit=said('km', 'km', 'km', 'km', 'км'),
    place=said('Ειρηνικός', 'The Pacific', 'El Pacífico', 'Stillehavet', 'Тихий океан'),
    head=said(
      'Τέσσερις άνθρωποι έκαναν τον γύρο του φεγγαριού. Τόσο μακριά δεν είχε πάει κανείς',
      'Four people fly around the Moon and back. Nobody had ever been that far',
      'Cuatro personas rodean la Luna y vuelven. Nadie había llegado tan lejos',
      'Fire mennesker flyver rundt om Månen og hjem igen. Ingen har været så langt væk',
      'Четверо облетели Луну и вернулись. Так далеко ещё никто не бывал',
    ),
    line=said(
      'Εμείς κολλάμε στον Περιφερειακό.',
      'We get stuck on the ring road.',
      'Nosotros nos atascamos en la circunvalación.',
      'Vi sidder fast på ringvejen.',
      'А мы стоим в пробке на объездной.',
    ),
    site='opb.org', url='https://www.opb.org/article/2026/04/10/artemis-ii-astronauts-return-from-moon-with-a-splashdown-to-close-out-a-record-breaking-lunar-voyage',
  ),
  news(
    'six-golds', date(2026, 2, 21), HOLIDAYS, big='6/6',
    place=said('Milano Cortina', 'Milano Cortina', 'Milano Cortina', 'Milano Cortina', 'Милан-Кортина'),
    head=said(
      'Έξι αγώνες, έξι χρυσά για τον Johannes Klæbo στους Χειμερινούς Ολυμπιακούς',
      'Six races, six golds for Johannes Klæbo at the Winter Olympics',
      'Seis carreras y seis oros para Johannes Klæbo en los Juegos de Invierno',
      'Seks løb og seks guld til Johannes Klæbo ved Vinter-OL',
      'Шесть гонок, шесть золотых: Йоханнес Клебо на зимней Олимпиаде',
    ),
    line=said(
      'Εμείς όταν χιονίζει δεν βγάζουμε ούτε το αμάξι.',
      'When it snows we don’t even take the car out.',
      'Cuando nieva, nosotros no sacamos ni el coche.',
      'Når det sner, tager vi ikke engang bilen ud.',
      'Мы, когда идёт снег, даже машину не выгоняем.',
    ),
    site='nbcnews.com', url='https://www.nbcnews.com/sports/olympics/klaebo-6-golds-winter-games-rcna260032',
  ),
  news(
    'nazgul', date(2026, 2, 18), HOLIDAYS, 
    big=said('Nazgul', 'Nazgul', 'Nazgul', 'Nazgul', 'Назгул'),
    place=said('Tesero', 'Tesero', 'Tesero', 'Tesero', 'Тезеро'),
    head=said(
      'Ένας σκύλος μπήκε στον αγώνα σκι των Ολυμπιακών και τερμάτισε κι αυτός',
      'A dog joins an Olympic ski race and crosses the finish line too',
      'Un perro se cuela en una carrera olímpica de esquí y cruza la meta',
      'En hund løber med i et olympisk skiløb og kommer også i mål',
      'Пёс выбежал на олимпийскую лыжную гонку и тоже финишировал',
    ),
    line=said(
      'Χωρίς αριθμό, χωρίς σκι και χωρίς προπόνηση.',
      'No number, no skis and no training.',
      'Sin dorsal, sin esquís y sin entrenar.',
      'Uden nummer, uden ski og uden træning.',
      'Без номера, без лыж и без тренировок.',
    ),
    site='sbs.com.au', url='https://www.sbs.com.au/news/article/dog-winter-olympics/llc8znnnb',
  ),
  news(
    'eclipse', date(2027, 8, 2), date(2027, 8, 1), big=None,
    place=said('Λούξορ', 'Luxor', 'Luxor', 'Luxor', 'Луксор'),
    head=said(
      'Ολική έκλειψη ηλίου, με έξι λεπτά σκοτάδι μέρα μεσημέρι',
      'A total eclipse of the Sun, with six minutes of darkness at midday',
      'Eclipse total de Sol, con seis minutos de oscuridad en pleno día',
      'Total solformørkelse med seks minutters mørke midt på dagen',
      'Полное солнечное затмение: шесть минут темноты средь бела дня',
    ),
    line=said(
      'Το μόνο διάλειμμα χωρίς διαφημίσεις.',
      'The only break without ads.',
      'La única pausa sin anuncios.',
      'Den eneste pause uden reklamer.',
      'Единственный перерыв без рекламы.',
    ),
    site='space.com', url='https://www.space.com/total-solar-eclipse-2027-complete-guide-where-when-how-to-see-it',
  ),
)
# fmt: on


def is_coming(one):
  """Whether it is about something that hasn't happened yet: it goes off before its day."""
  return one.until < one.day


def on_air(today, clubs_of=(), are_ours=True):
  """What may be on today, whatever is closest to today first. are_ours: from what our clubs do,
  or from the rest of the world. clubs_of: the clubs of whoever watches. What a closed club does
  (clubs.CLOSED) is only for the ones who are in it."""
  found = [
    one
    for one in ALL
    if bool(one.club) == are_ours
    and today <= one.until
    and (is_coming(one) or one.day <= today)
    and (one.club not in clubs.CLOSED or one.club in clubs_of)
  ]
  return sorted(found, key=lambda one: abs((one.day - today).days))


def turn(found, had=(), clubs_of=()):
  """Whose turn it is on a screen that has had these, the last one at the end: one from their own
  clubs that they haven't had, then any other of those, and after all of them the one from longest
  ago."""

  def rank(one):
    return (had.index(one.key) + 1, 0) if one.key in had else (0, one.club not in clubs_of)

  return min(found, key=rank)


def of_the_day(found, today):
  """What the news at eight have: whatever is new, and when nothing is, another one every day."""
  first = found[0]
  is_new = abs((first.day - today).days) <= NEW
  return first if is_new else found[today.toordinal() % len(found)]
