"""What the paper of the old city says on New Year's Eve on Poures TV (control/tv_old_city.py): gas
lamps, bowler hats and a boy on the corner who shouts the headlines (Lipis, 2026-12-31: "all the
news and everything is about that", "it's closing the 25 years of Poures").

1. For one evening, the one of 31 December 2026. It goes off the air by itself when it is
   midnight in the old city too, seven hours after us (ENDS). Then this file has nothing to say.
2. The city speaks English, as in every old film, and under the picture are subtitles in the
   language of the page (`said`). They are all that runs along the bottom as well, so they fit in
   two lines of a small window.
3. FOR_ALL is for whoever turns the TV on: a New Year's Eve in the old city and the 25 years of the
   club. FOR_US is there while there is a night of the Poker club to talk about, and only for
   whoever may hear of it (tv_reunion.tonight). Nobody of us has a name in either.
4. A headline is a joke that nobody can take for news of today. What it says about us is true.
5. `when`: some are only true before midnight (EVE) or after it (NEW).

Plain module: no App Engine imports. Tests in tests/old_city_test.py."""

from collections import namedtuple
from datetime import datetime

# In UTC, as the server counts.
BEGINS = datetime(2026, 12, 31, 15)
ENDS = datetime(2027, 1, 1, 5)
YEAR = 2027  # the one that comes

PAPER = 'The Five Potatoes Gazette'
OFFICE = 'Five Potatoes Telegraph Company'

EVE, NEW, ANY = 'eve', 'new', ''

# over, head, under: how the paper prints it. said: {language: all of it in one or two sentences}.
Page = namedtuple('Page', 'key over head under said when', defaults=(ANY,))
# lines: what is pasted on it, one strip after the other.
Wire = namedtuple('Wire', 'sender to lines said when', defaults=(ANY,))


def said(el, en, es, da, ru):
  return {'el': el, 'en': en, 'es': es, 'da': da, 'ru': ru}


# fmt: off
FOR_ALL = (
  Page('lamps', 'The City', 'Gas lamps to burn all night', 'Moths delighted. Lamplighters ask for double pay.', said(
    'Τα φανάρια θα μείνουν αναμμένα όλη νύχτα. Οι σκόροι πανηγυρίζουν.',
    'The gas lamps burn all night. The moths are delighted.',
    'Las farolas de gas arderán toda la noche. Las polillas, encantadas.',
    'Gaslygterne brænder hele natten. Møllene jubler.',
    'Газовые фонари будут гореть всю ночь. Мотыльки в восторге.',
  )),
  Page('hats', 'Fashion', 'Bowler hats sold out. Heads still available.', 'The last one went for a sack of potatoes.', said(
    'Τελείωσαν τα καπέλα. Το τελευταίο πουλήθηκε για ένα τσουβάλι πατάτες.',
    'Bowler hats are sold out. The last one went for a sack of potatoes.',
    'Se agotaron los bombines. El último se vendió por un saco de patatas.',
    'Bowlerhattene er udsolgt. Den sidste gik for en sæk kartofler.',
    'Котелки распроданы. Последний ушёл за мешок картошки.',
  )),
  Page('truce', 'Crime', 'Potatoes and French fries sign a truce', 'Nobody gets mashed until the morning.', said(
    'Πατάτες και τηγανητές υπέγραψαν ανακωχή. Ως το πρωί δεν λιώνει κανείς.',
    'Potatoes and French fries have signed a truce. Nobody gets mashed until the morning.',
    'Patatas y patatas fritas firman una tregua. Hasta mañana nadie acaba en puré.',
    'Kartofler og pomfritter har våbenhvile. Ingen bliver til mos før i morgen.',
    'Картошка и картошка фри заключили перемирие. До утра никого не разомнут.',
  )),
  Page('jubilee', 'Jubilee', 'Poures to turn 25 in 2027', 'It began in an internet café. This paper asks what an internet is.', said(
    'Οι Πουρέδες γίνονται 25 το 2027. Άρχισαν σε internet café, ό,τι κι αν είναι αυτό.',
    'Poures turns 25 in 2027. It began in an internet café, whatever that is.',
    'Poures cumple 25 años en 2027. Empezó en un cibercafé, sea lo que sea.',
    'Poures fylder 25 i 2027. Det begyndte på en netcafé, hvad det så end er.',
    'Poures исполняется 25 в 2027-м. Начали в интернет-кафе, что бы это ни было.',
  )),
  Page('diet', 'Society', 'Whole city gives up fries for the New Year', 'Until the second of January.', said(
    'Όλη η πόλη κόβει τις τηγανητές με τη νέα χρονιά. Ως τις 2 Ιανουαρίου.',
    'The whole city gives up fries for the New Year. Until the second of January.',
    'Toda la ciudad deja las patatas fritas en Año Nuevo. Hasta el 2 de enero.',
    'Hele byen dropper pomfritter i det nye år. Indtil den 2. januar.',
    'Весь город с Нового года бросает картошку фри. До второго января.',
  )),
  Page('tennis', 'Sport', 'Lawn tennis due in eleven years', 'Potatoes are already warming up.', said(
    'Το τένις στο γρασίδι θα βγει σε έντεκα χρόνια. Οι πατάτες κάνουν ήδη ζέσταμα.',
    'Lawn tennis will be invented in eleven years. The potatoes are already warming up.',
    'El tenis sobre hierba se inventará en once años. Las patatas ya están calentando.',
    'Tennis på græs bliver opfundet om elleve år. Kartoflerne varmer allerede op.',
    'Теннис на траве изобретут через одиннадцать лет. Картофелины уже разминаются.',
  )),
  Page('runner', 'Health', 'Man vows to run every morning', 'Nobody is chasing him.', said(
    'Κύριος υπόσχεται να τρέχει κάθε πρωί. Δεν τον κυνηγάει κανείς.',
    'A man vows to run every morning. Nobody is chasing him.',
    'Un hombre promete correr cada mañana. No lo persigue nadie.',
    'En mand lover at løbe hver morgen. Der er ingen efter ham.',
    'Мужчина обещает бегать каждое утро. За ним никто не гонится.',
  )),
  Page('fog', 'The Weather', 'Fog, soot, and a chance of confetti', 'Hold on to your hat, and to nobody else’s.', said(
    'Ο καιρός: ομίχλη, καπνιά και τοπικά κομφετί. Κρατήστε τα καπέλα σας.',
    'The weather: fog, soot, and a chance of confetti. Hold on to your hat.',
    'El tiempo: niebla, hollín y confeti en algunas zonas. Sujetaos el sombrero.',
    'Vejret: tåge, sod og lokalt konfetti. Hold på hatten.',
    'Погода: туман, копоть и местами конфетти. Держите шляпы.',
  )),
  Page('potato', 'From the Rooftops', 'Giant potato seen over the city', 'It comes down at midnight. Bring butter.', said(
    'Μια τεράστια πατάτα πάνω από την πόλη. Πέφτει τα μεσάνυχτα. Φέρτε βούτυρο.',
    'A giant potato over the city. It comes down at midnight. Bring butter.',
    'Una patata gigante sobre la ciudad. Cae a medianoche. Traed mantequilla.',
    'En kæmpekartoffel over byen. Den falder ved midnat. Tag smør med.',
    'Над городом гигантская картофелина. Упадёт в полночь. Несите масло.',
  ), EVE),
  Page('horses', 'Traffic', 'Horses will not work after midnight', '“We have plans,” says Number 14.', said(
    'Τα άλογα σχολάνε τα μεσάνυχτα. «Έχουμε κανονίσει», λέει το νούμερο 14.',
    'The horses stop work at midnight. “We have plans,” says Number 14.',
    'Los caballos terminan a medianoche. «Tenemos planes», dice el número 14.',
    'Hestene holder fri fra midnat. »Vi har en aftale,« siger nummer 14.',
    'Лошади работают до полуночи. «У нас планы», — говорит номер 14.',
  ), EVE),
  Page('landed', 'Late City Final', 'Potato lands. City mashed, but happy.', 'Nobody was hurt. Some were buttered.', said(
    'Η πατάτα προσγειώθηκε. Η πόλη έγινε πουρές, και χαίρεται.',
    'The potato has landed. The city is mash, and happy about it.',
    'La patata ha aterrizado. La ciudad es puré, y tan contenta.',
    'Kartoflen er landet. Byen er blevet til mos, og den er glad.',
    'Картофелина приземлилась. Город превратился в пюре и счастлив.',
  ), NEW),
  Page('on-time', 'Extra! Extra!', 'New Year arrives on time', 'Nothing in this city ever had.', said(
    'Ο νέος χρόνος ήρθε στην ώρα του. Σε αυτή την πόλη δεν έχει ξαναγίνει.',
    'The New Year came on time. Nothing in this city ever had.',
    'El Año Nuevo llegó puntual. En esta ciudad nunca había pasado.',
    'Det nye år kom til tiden. Det er der ellers intet, der gør i denne by.',
    'Новый год пришёл вовремя. В этом городе такого ещё не бывало.',
  ), NEW),
)

# {year}, {hour}: of the game (tv_reunion.Night).
FOR_US = (
  Page('gang', 'Extra! Extra!', 'The old gang is back in town', 'Together for the first time in years. City counts its spoons.', said(
    'Η παλιά συμμορία ξανά μαζί, μετά από χρόνια. Η πόλη μετράει τα κουτάλια της.',
    'The old gang is back together, for the first time in years. The city counts its spoons.',
    'La vieja banda, junta otra vez después de años. La ciudad cuenta sus cucharas.',
    'Den gamle bande er samlet igen, efter alle de år. Byen tæller sine skeer.',
    'Старая банда снова вместе, впервые за много лет. Город пересчитывает ложки.',
  )),
  Page('event', 'Tonight, {hour}', 'Main Event! City holds its breath.', 'The PSOP {year}, under the street, by gaslight.', said(
    'Απόψε, {hour}: PSOP {year} Main Event. Όλη η πόλη κρατάει την ανάσα της.',
    'Tonight, {hour}: the PSOP {year} Main Event. The whole city is holding its breath.',
    'Esta noche, {hour}: PSOP {year} Main Event. La ciudad contiene la respiración.',
    'I nat kl. {hour}: PSOP {year} Main Event. Hele byen holder vejret.',
    'Сегодня, {hour}: PSOP {year} Main Event. Весь город затаил дыхание.',
  )),
  Page('police', 'Crime', 'Police hear of the game. Ask to be dealt in.', '“Purely for the investigation.”', said(
    'Η αστυνομία έμαθε για το Main Event. Ζητάει κι αυτή φύλλα. Για τις έρευνες.',
    'The police have heard of the Main Event. They ask to be dealt in. For the investigation.',
    'La policía se ha enterado del Main Event. Pide cartas. Para la investigación.',
    'Politiet har hørt om Main Event. De vil have kort. For efterforskningens skyld.',
    'Полиция узнала про Main Event. Просит раздать и ей. В интересах следствия.',
  )),
  Page('ace', 'Lost and Found', 'Fifth ace found in a boot', 'Its owner may collect it after the game.', said(
    'Βρέθηκε πέμπτος άσος σε μια μπότα. Όποιος τον έχασε, ας περάσει μετά.',
    'A fifth ace was found in a boot. Its owner may collect it after the game.',
    'Hallado un quinto as en una bota. Su dueño puede pasar tras la partida.',
    'Et femte es er fundet i en støvle. Ejeren kan hente det efter spillet.',
    'В сапоге найден пятый туз. Владелец может забрать его после игры.',
  )),
  Page('casino', 'Society', 'Casino under the street. Street denies it.', 'Velvet, gaslight, and one chair that wobbles.', said(
    'Καζίνο κάτω από τον δρόμο. Ο δρόμος αρνείται. Βελούδο, και μία καρέκλα κουτσή.',
    'A casino under the street. The street denies it. Velvet, and one chair that wobbles.',
    'Un casino bajo la calle. La calle lo niega. Terciopelo, y una silla que cojea.',
    'Et kasino under gaden. Gaden nægter. Fløjl, og én stol, der vipper.',
    'Под улицей казино. Улица всё отрицает. Бархат и один шаткий стул.',
  )),
  Page('fold', 'Jubilee', 'Poures turns 25. Still cannot fold.', 'Twenty-five years of “I had a feeling”.', said(
    'Το 2027 οι Πουρέδες γίνονται 25. Πάσο δεν έμαθαν ακόμα να πηγαίνουν.',
    'In 2027 Poures turns 25. It still has not learned to fold.',
    'En 2027 Poures cumple 25 años. A retirarse todavía no ha aprendido.',
    'I 2027 fylder Poures 25. At folde har de stadig ikke lært.',
    'В 2027 году Poures исполняется 25. Пасовать так и не научились.',
  )),
  Page('friends', 'Society', 'Old friends meet. “You have not changed.”', 'All of them bluffing.', said(
    'Παλιοί φίλοι ξαναβρίσκονται. «Δεν άλλαξες καθόλου.» Μπλοφάρουν όλοι.',
    'Old friends meet again. “You have not changed at all.” All of them are bluffing.',
    'Viejos amigos se reencuentran. «No has cambiado nada.» Todos van de farol.',
    'Gamle venner mødes igen. »Du har slet ikke forandret dig.« De bluffer alle sammen.',
    'Старые друзья встретились снова. «Ты совсем не изменился». Блефуют все.',
  )),
  Page('hats-off', 'The Casino', 'House asks for hats off. Nobody moves.', 'They must be holding something.', said(
    'Το καζίνο ζητάει να βγουν τα καπέλα. Δεν κουνιέται κανείς. Κάτι κρατάνε.',
    'The casino asks for hats off. Nobody moves. They must be holding something.',
    'El casino pide quitarse el sombrero. Nadie se mueve. Algo tendrán.',
    'Kasinoet beder om, at hattene tages af. Ingen rører sig. De må have noget.',
    'Казино просит снять шляпы. Никто не шевелится. Что-то у них есть.',
  )),
  Page('mayor', 'City Hall', 'Mayor moves midnight. Main Event may run late.', 'Fireworks will wait for the river.', said(
    'Τα μεσάνυχτα αναβάλλονται λόγω Main Event. Τα πυροτεχνήματα περιμένουν το river.',
    'Midnight is postponed because of the Main Event. The fireworks will wait for the river.',
    'La medianoche se aplaza por el Main Event. Los fuegos artificiales esperan al river.',
    'Midnat er udsat på grund af Main Event. Fyrværkeriet venter på river.',
    'Полночь перенесли из-за Main Event. Фейерверк ждёт ривера.',
  ), EVE),
  Page('dealt', 'First Edition', 'New Year is dealt. Nobody has looked yet.', 'It could be anything. It could be aces.', said(
    'Μοιράστηκε η νέα χρονιά. Κανείς δεν κοίταξε ακόμα τα φύλλα του.',
    'The New Year has been dealt. Nobody has looked at their cards yet.',
    'Se ha repartido el Año Nuevo. Nadie ha mirado aún sus cartas.',
    'Det nye år er delt ud. Ingen har kigget på sine kort endnu.',
    'Новый год раздали. В свои карты никто ещё не смотрел.',
  ), NEW),
  Page('milk', 'The City', 'Nobody home before the milkman', 'The milkman is at the table too.', said(
    'Κανείς δεν γυρίζει σπίτι πριν από τον γαλατά. Κάθεται κι αυτός στο τραπέζι.',
    'Nobody goes home before the milkman. He is at the table too.',
    'Nadie vuelve a casa antes que el lechero. Él también está en la mesa.',
    'Ingen går hjem før mælkemanden. Han sidder også ved bordet.',
    'Домой никто не вернётся раньше молочника. Он тоже за столом.',
  )),
)

WIRES = (
  Wire('2026', '2027', ('Leaving at midnight', 'Key is under the potato', 'Please water the plants'), said(
    '«Φεύγω τα μεσάνυχτα. Το κλειδί είναι κάτω από την πατάτα. Πότιζε τα φυτά.»',
    '“Leaving at midnight. The key is under the potato. Please water the plants.”',
    '«Me voy a medianoche. La llave está debajo de la patata. Riega las plantas.»',
    '»Rejser ved midnat. Nøglen ligger under kartoflen. Husk at vande blomsterne.«',
    '«Уезжаю в полночь. Ключ под картофелиной. Поливай цветы».',
  ), EVE),
  Wire('2027', '2026', ('Arrived safely', 'Found the key', 'Who ate the potato'), said(
    '«Έφτασα καλά. Το κλειδί το βρήκα. Την πατάτα ποιος την έφαγε;»',
    '“Arrived safely. Found the key. Who ate the potato?”',
    '«He llegado bien. Encontré la llave. ¿Quién se comió la patata?»',
    '»Kommet godt frem. Fandt nøglen. Hvem spiste kartoflen?«',
    '«Доехал хорошо. Ключ нашёл. Кто съел картофелину?»',
  ), NEW),
)
TO_THE_GANG = Wire('The Cellar', 'The Old Gang', ('It has been too long', 'Bring hats and chips', 'Leave the excuses at home'), said(
  '«Πέρασε πολύς καιρός. Φέρτε καπέλα και μάρκες. Τις δικαιολογίες, σπίτι.»',
  '“It has been too long. Bring hats and chips. Leave the excuses at home.”',
  '«Ha pasado demasiado tiempo. Traed sombreros y fichas. Las excusas, en casa.»',
  '»Det er alt for længe siden. Tag hatte og jetoner med. Lad undskyldningerne ligge.«',
  '«Сколько лет! Берите шляпы и фишки. Отговорки оставьте дома».',
))

# A lamp for every year since the first one.
UNLIT = said(
  'Ένα φανάρι για κάθε χρόνο μας από το 2002. Το 25ο ανάβει τα μεσάνυχτα.',
  'One lamp for every year of Poures since 2002. The 25th is lit at midnight.',
  'Una farola por cada año de Poures desde 2002. La 25 se enciende a medianoche.',
  'En lygte for hvert år med Poures siden 2002. Nummer 25 tændes ved midnat.',
  'По фонарю за каждый год Poures с 2002-го. Двадцать пятый зажгут в полночь.',
)
LIT = said(
  'Άναψαν και τα 25. Καλή χρονιά, Πουρέδες!',
  'All 25 of them are lit. Happy New Year, Poures!',
  'Las 25 están encendidas. ¡Feliz año, Poures!',
  'Alle 25 er tændt. Godt nytår, Poures!',
  'Горят все 25. С Новым годом, Poures!',
)
# {count}: how many of them come.
HATS = said(
  'Από την ομίχλη βγαίνουν {count} καπέλα. Πρώτη φορά μαζί μετά από χρόνια.',
  '{count} hats step out of the fog. Together for the first time in years.',
  'De la niebla salen {count} sombreros. Juntos por primera vez en años.',
  '{count} hatte træder ud af tågen. Samlet for første gang i årevis.',
  'Из тумана выходят шляпы, их {count}. Впервые вместе за много лет.',
)

# Why somebody sees it, under the screen.
WHY = {
  'gazette': said(
    'Το βλέπεις γιατί ο μικρός στη γωνία δεν λέει να σταματήσει να φωνάζει.',
    'You see this because the boy on the corner will not stop shouting.',
    'Lo ves porque el chico de la esquina no deja de gritar.',
    'Du ser den, fordi drengen på hjørnet ikke vil holde op med at råbe.',
    'Ты это видишь, потому что мальчишка на углу никак не замолчит.',
  ),
  'lamps': said(
    'Το βλέπεις γιατί κάποιος πρέπει να ανάβει τα φανάρια.',
    'You see this because somebody has to light the lamps.',
    'Lo ves porque alguien tiene que encender las farolas.',
    'Du ser den, fordi nogen skal tænde lygterne.',
    'Ты это видишь, потому что кто-то должен зажигать фонари.',
  ),
  'telegram': said(
    'Το βλέπεις γιατί ο ταχυδρόμος χτύπησε δύο φορές.',
    'You see this because the postman rang twice.',
    'Lo ves porque el cartero llamó dos veces.',
    'Du ser den, fordi postbuddet ringede på to gange.',
    'Ты это видишь, потому что почтальон звонил дважды.',
  ),
  'gang': said(
    'Το βλέπεις γιατί απόψε γυρίζουν όλοι.',
    'You see this because tonight they are all coming back.',
    'Lo ves porque esta noche vuelven todos.',
    'Du ser den, fordi de alle kommer tilbage i nat.',
    'Ты это видишь, потому что сегодня все возвращаются.',
  ),
}
# fmt: on


def is_on(now):
  return BEGINS <= now < ENDS


def true_now(found, is_new):
  """The ones that somebody can still say. is_new: the year has changed."""
  return [one for one in found if one.when in (ANY, NEW if is_new else EVE)]


def dateline(is_new):
  """What a paper of that night has under its name."""
  return 'January 1, 1863' if is_new else 'December 31, 1862'
