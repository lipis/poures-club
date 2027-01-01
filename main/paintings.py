"""The works of art on Poures TV (control/tv_gallery.py), for no reason at all. Lipis, 2026-12-30:
"don't forget to put in a bit of Picasso, some work of art, irrelevant".

All of them belong to everybody: whoever painted them died more than seventy years ago, and none
is younger than 1930. The files are from Wikimedia Commons, where each is in the public domain
under the name in `file` (commons.wikimedia.org/wiki/File:...), smaller than over there and
without what was around the painting in the photo.

There is nothing of Picasso's, and there can't be: he died in 1973, so his works belong to his
heirs until the end of 2043. In their place is a canvas of ours, in his manner (picasso.py).

The titles and the years are the ones of the museums. The lines are ours. No App Engine imports.
Tests in tests/paintings_test.py.
"""

import collections

FREE_AFTER = 70  # years from the death of whoever painted it
WIDE, SMALL = 1440, 760  # the most that a file has on its long side, for a TV and for a phone

# key: its files, static/img/art/<key>.webp and <key>-small.webp, as big as `size` says. at: where
# the camera begins, in hundredths of its sides. died: the year. about: the year is only about
# right. is_closed: only for us, as everything with cards in it. is_christmas: only while the
# trees are up (seasons.christmas()).
Painting = collections.namedtuple(
  'Painting',
  'key painter died title year where line size at file about is_closed is_christmas',
  defaults=(False, False, False),
)

# fmt: off
ALL = (
  Painting('potato', 'Vincent van Gogh', 1890, 'Οι πατατοφάγοι', 1885, 'Van Gogh Museum, Amsterdam', 'Ακατάλληλο για πατάτες.', (1280, 907), (37, 72), 'Vincent van Gogh - The potato eaters - Google Art Project (5776925).jpg'),
  Painting('wave', 'Hokusai', 1849, 'Το μεγάλο κύμα στην Kanagawa', 1831, 'The Met', 'Κάποιος άφησε τη βρύση ανοιχτή.', (1440, 968), (42, 27), 'Tsunami by hokusai 19th century.jpg', True),
  Painting('starry', 'Vincent van Gogh', 1890, 'Έναστρη νύχτα', 1889, 'MoMA', 'Τη νύχτα αυτή τη ζωγράφισε μέρα.', (1440, 1140), (52, 34), 'Van Gogh - Starry Night - Google Art Project.jpg'),
  Painting('pearl', 'Johannes Vermeer', 1675, 'Το κορίτσι με το μαργαριταρένιο σκουλαρίκι', 1665, 'Mauritshuis, Den Haag', 'Τη φώναξαν για φαγητό.', (1216, 1440), (62, 54), '1665 Girl with a Pearl Earring.jpg', True),
  Painting('boating', 'Pierre-Auguste Renoir', 1919, 'Το γεύμα των κωπηλατών', 1881, 'The Phillips Collection, Washington', 'Κανείς δεν σηκώνεται να μαζέψει το τραπέζι.', (1280, 948), (53, 74), 'Pierre-Auguste Renoir - Luncheon of the Boating Party - Google Art Project.jpg'),
  Painting('carols', 'Νικηφόρος Λύτρας', 1904, 'Τα κάλαντα', 1872, 'Ιδιωτική συλλογή', 'Να τα πούμε;', (1181, 791), (48, 53), 'Lytras Nikiforos Carols.jpeg', is_christmas=True),
  Painting('concert', 'Γεώργιος Ιακωβίδης', 1932, 'Παιδική συναυλία', 1900, 'Εθνική Πινακοθήκη, Αθήνα', 'Οι γείτονες έχουν άλλη άποψη.', (1280, 905), (54, 45), "Children's Concert by George Iakovidis.jpg"),
  Painting('scream', 'Edvard Munch', 1944, 'Η κραυγή', 1893, 'Nasjonalmuseet, Oslo', 'Διπλό λάθος στο match point.', (1097, 1440), (40, 14), 'Edvard Munch, 1893, The Scream, oil, tempera and pastel on cardboard, 91 x 73 cm, National Gallery of Norway.jpg'),
  Painting('kiss', 'Gustav Klimt', 1918, 'Το φιλί', 1908, 'Belvedere, Wien', 'Κανείς από τους δύο δεν κρατάει σκορ.', (1435, 1440), (52, 62), 'The Kiss - Gustav Klimt - Google Cultural Institute.jpg'),
  Painting('mona', 'Leonardo da Vinci', 1519, 'Mona Lisa', 1503, 'Musée du Louvre, Paris', 'Ξέρει ποιος θα κερδίσει. Δεν το λέει.', (966, 1440), (48, 82), 'Mona Lisa, by Leonardo da Vinci, from C2RMF retouched.jpg', True),
  Painting('hunters', 'Pieter Bruegel', 1569, 'Κυνηγοί στο χιόνι', 1565, 'Kunsthistorisches Museum, Wien', 'Στο βάθος παίζουν ήδη.', (1280, 911), (70, 58), 'Pieter Bruegel the Elder - Hunters in the Snow (Winter) - Google Art Project.jpg'),
  Painting('wedding', 'Pieter Bruegel', 1569, 'Ο γάμος των χωρικών', 1567, 'Kunsthistorisches Museum, Wien', 'Το φαγητό έρχεται πάνω σε μια πόρτα.', (1440, 995), (68, 68), 'Pieter Bruegel the Elder - Peasant Wedding - Google Art Project 2.jpg', True),
  Painting('fog', 'Caspar David Friedrich', 1840, 'Ο οδοιπόρος πάνω από τη θάλασσα της ομίχλης', 1817, 'Hamburger Kunsthalle', 'Έφτασε στην κορυφή. Ψάχνει σήμα.', (1124, 1440), (78, 40), 'Caspar David Friedrich - Wanderer above the sea of fog.jpg', True),
  Painting('gothic', 'Grant Wood', 1942, 'American Gothic', 1930, 'Art Institute of Chicago', 'Έχασαν στο μικτό διπλό.', (1193, 1440), (56, 72), 'Grant Wood - American Gothic - Google Art Project.jpg'),
  Painting('meninas', 'Diego Velázquez', 1660, 'Las Meninas', 1656, 'Museo del Prado, Madrid', 'Μπήκαν όλοι στη φωτογραφία. Και ο σκύλος.', (1251, 1440), (48, 72), 'Las Meninas, by Diego Velázquez, from Prado in Google Earth.jpg'),
  Painting('square', 'Kazimir Malevich', 1935, 'Μαύρο τετράγωνο', 1915, 'Πινακοθήκη Tretyakov, Μόσχα', 'Μη χτυπάς την τηλεόραση. Έτσι είναι.', (1440, 1440), (50, 40), 'Kazimir Malevich, 1915, Black Suprematic Square, oil on linen canvas, 79.5 x 79.5 cm, Tretyakov Gallery, Moscow.jpg'),
  Painting('rally', 'John Lavery', 1941, 'A Rally', 1885, 'Glasgow Museums', 'Το μόνο σχετικό.', (1280, 1357), (25, 62), 'SirJohnLaveryARally1885.jpg'),
  Painting('watch', 'Rembrandt', 1669, 'Η νυχτερινή περίπολος', 1642, 'Rijksmuseum, Amsterdam', 'Μέρα ήταν. Νύχτα την έκανε το βερνίκι.', (960, 781), (47, 62), 'The Nightwatch by Rembrandt - Rijksmuseum.jpg'),
  Painting('mother', 'James McNeill Whistler', 1903, 'Η μητέρα του Whistler', 1871, 'Musée d’Orsay, Paris', 'Περιμένει να αρχίσει το ματς.', (1440, 1281), (58, 49), 'Whistlers Mother high res.jpg'),
  Painting('mondrian', 'Piet Mondrian', 1944, 'Σύνθεση με κόκκινο, μπλε και κίτρινο', 1930, 'Kunsthaus Zürich', 'Κοίτα τις γραμμές. Ήταν μέσα.', (1237, 1272), (24, 70), 'Piet Mondriaan, 1930 - Mondrian Composition II in Red, Blue, and Yellow.jpg'),
  Painting('kandinsky', 'Wassily Kandinsky', 1944, 'Σύνθεση VIII', 1923, 'Guggenheim Museum', 'Το πλάνο του προπονητή.', (1090, 755), (66, 46), 'Vassily Kandinsky, 1923 - Composition 8, huile sur toile, 140 cm x 201 cm, Musée Guggenheim, New York.jpg'),
  Painting('jatte', 'Georges Seurat', 1891, 'Κυριακή στην Grande Jatte', 1884, 'Art Institute of Chicago', 'Όλοι κοιτάνε αριστερά. Κάτι παίζει.', (1440, 959), (58, 40), 'A Sunday on La Grande Jatte, Georges Seurat, 1884.jpg'),
  Painting('rainy', 'Gustave Caillebotte', 1894, 'Παρίσι, μια μέρα με βροχή', 1877, 'Art Institute of Chicago', 'Το ματς αναβάλλεται.', (1440, 1091), (30, 66), 'Gustave Caillebotte - Paris Street; Rainy Day - Google Art Project.jpg'),
  Painting('milkmaid', 'Johannes Vermeer', 1675, 'Η γαλατού', 1660, 'Rijksmuseum, Amsterdam', 'Ρίχνει το ίδιο γάλα εδώ και τρεισήμισι αιώνες.', (1280, 1435), (36, 63), 'Johannes Vermeer - Het melkmeisje - Google Art Project.jpg', True),
  Painting('bedroom', 'Vincent van Gogh', 1890, 'Το υπνοδωμάτιο', 1888, 'Van Gogh Museum, Amsterdam', 'Συμμάζεψε. Περίμενε μουσαφίρη.', (960, 762), (60, 42), 'Vincent van Gogh - De slaapkamer - Google Art Project.jpg'),
  Painting('surprised', 'Henri Rousseau', 1910, 'Τίγρης σε τροπική καταιγίδα', 1891, 'National Gallery, London', 'Ζούγκλα δεν είχε δει ποτέ. Φαίνεται;', (1280, 1023), (50, 72), 'Surprised-Rousseau.jpg'),
  Painting('folies', 'Édouard Manet', 1883, 'Ένα μπαρ στο Folies-Bergère', 1882, 'The Courtauld, London', 'Παράγγειλε, σε είδε.', (1280, 956), (72, 78), 'Edouard Manet, A Bar at the Folies-Bergère.jpg'),
  Painting('blossom', 'Vincent van Gogh', 1890, 'Ανθισμένη αμυγδαλιά', 1890, 'Van Gogh Museum, Amsterdam', 'Δώρο στον ανιψιό του, που μόλις είχε γεννηθεί.', (1440, 1138), (34, 62), 'Vincent van Gogh - Almond blossom - Google Art Project.jpg'),
  Painting('arcimboldo', 'Giuseppe Arcimboldo', 1593, 'Vertumnus', 1591, 'Skokloster slott', 'Ο αυτοκράτορας, σε σαλάτα.', (960, 1180), (40, 78), 'Arcimboldovertemnus.jpeg'),
  Painting('dogs', 'C. M. Coolidge', 1934, 'A Friend in Need', 1903, '', 'Κοίτα κάτω από το τραπέζι.', (1440, 1021), (66, 62), 'A Friend in Need 1903 C.M.Coolidge.jpg', is_closed=True),
)
# fmt: on


def on_show(in_crew, is_christmas):
  """The ones that may hang on the wall now. in_crew: whoever watches is one of us."""
  return [
    one for one in ALL if (in_crew or not one.is_closed) and (is_christmas or not one.is_christmas)
  ]
