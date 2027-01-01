"""Poures Radio: what it plays, and what the studio says between the songs.

It is next to Poures TV, for whoever has their hands full or their phone in a pocket, and it never
stops. What is on goes by the clock and by nothing else (site/station-clock.ts), so everybody who
has it on hears the same: pips and the news on the hour, and then a song, a word, and a song.

Nobody asks us for rights. Whoever wrote these has been dead for more than a century, and what we
have done to them is ours. Only the bands of the Studio are alive (studio.py): their songs come in
between, whole, and because they have said so themselves. The notes of ours are in
site/station-songs.ts and site/radio-songs.ts. They are files, because a page that makes its music by
itself stops when the phone goes in a pocket, and nobody would call that a radio.
bin/radio_songs.mjs plays them once and keeps them in static/radio/, and writes in
station_files.json what we have to know of each.

The voice belongs to the phone. Nothing that it says is a file, so it knows the news: the page has
the words (control/station.py), in its own language and in English for a phone with no voice for it,
and they are written on the page too, for whoever has it on without the sound. The songs wait for
nobody: with no voice at all it is still a radio.

Here are the songs and the words, with plain values in and out."""

import collections
import json
import os
import re

import greek
import radio

HERE = os.path.dirname(os.path.abspath(__file__))

# title, by: what it was, whose and from when. now: what we have made of it. says: whoever is at the
# microphone, before it. They are read out, so there is nothing in there that only eyes understand.
Song = collections.namedtuple('Song', 'title by now says')


def older(name, says):
  """One of those that had a remix before there was a station."""
  song = radio.SONGS[name]
  return Song(song.title, song.by, song.now, says)


SONGS = {
  'seikilos': older(
    'seikilos',
    'Το πιο παλιό τραγούδι που έχουμε ολόκληρο. Ήταν γραμμένο σε ένα μνήμα, και λέει: όσο ζεις, λάμπε. Εμείς του βάλαμε house.',
  ),
  'satie': older(
    'satie',
    'Ερίκ Σατί, αργά και με πόνο. Έτσι το έγραψε ο ίδιος πάνω στην παρτιτούρα. Ήξερε από τρίτο σετ.',
  ),
  'bizet': older(
    'bizet',
    'Η Χαμπανέρα, από την Κάρμεν. Το reggaeton υπήρχε από το 1875, απλώς κανείς δεν το είχε πει στο μπάσο.',
  ),
  'grieg': older(
    'grieg',
    'Στο παλάτι του βασιλιά του βουνού. Αρχίζει ήσυχα και μετά ξεφεύγει, σαν οικογενειακό τραπέζι.',
  ),
  'bach': older(
    'bach',
    'Μπαχ. Βάλτε το δυνατά, και ο γείτονας θα νομίζει ότι από πάνω μένει κόμης.',
  ),
  'offenbach': Song(
    'Καν καν, από τον Ορφέα στον Άδη',
    'Ζακ Όφενμπαχ, 1858',
    'drum & bass',
    'Το καν καν, από το 1858. Ήταν τόσο γρήγορο, που το drum and bass χρειάστηκε πάνω από έναν αιώνα για να το φτάσει.',
  ),
  'beethoven': Song(
    'Ωδή στη χαρά, από την Ενάτη',
    'Λούντβιχ βαν Μπετόβεν, 1824',
    'italo disco',
    'Μπετόβεν, η Ωδή στη χαρά. Όπως θα ήταν, αν είχε πάει έστω μία φορά διακοπές στο Ρίμινι.',
  ),
  'elise': Song(
    'Για την Ελίζα',
    'Λούντβιχ βαν Μπετόβεν, 1810',
    'hip hop',
    'Για την Ελίζα. Ποια ήταν, κανείς δεν το ξέρει με σιγουριά. Ελίζα, αν μας ακούς, έχεις μήνυμα από το 1810.',
  ),
  'mozart': Song(
    'Τουρκικό εμβατήριο',
    'Βόλφγκανγκ Αμαντέους Μότσαρτ, γύρω στο 1783',
    'τσιφτετέλι',
    'Μότσαρτ, το Τουρκικό εμβατήριο. Το κάναμε τσιφτετέλι, γιατί κάποιος έπρεπε να το κάνει.',
  ),
  'pachelbel': Song(
    'Κανόνας σε ρε μείζονα',
    'Γιόχαν Πάχελμπελ, γύρω στο 1690',
    'trance',
    'Ο Κανόνας του Πάχελμπελ. Το τσέλο παίζει τις ίδιες οκτώ νότες από την αρχή ως το τέλος. Ας του πει κάποιος ένα μπράβο.',
  ),
}

# What is on when nobody sings, by the names of their files: the news with the pips in front, and
# what goes between two songs.
NEWS = 'news'
PIPS = 5  # seconds of the news before the hour
RESTS = ('break-1', 'break-2', 'break-3')

# What they say between two songs when there is no news.
HELLO = 'Poures Radio. Τα νέα του club.'
NO_NEWS = 'Κανένα νέο. Αυτό είναι καλό νέο.'
TALK = (
  'Η κίνηση στους δρόμους. Καθυστερήσεις προς το φιλέ. Προτιμήστε το βάθος του γηπέδου.',
  'Απολεσθέντα. Χάθηκε ένα πρώτο σερβίς. Όποιος το βρει, παρακαλείται να το βάλει μέσα.',
  'Διαγωνισμός. Ο πρώτος που θα μας πάρει τηλέφωνο κερδίζει. Δεν έχουμε τηλέφωνο.',
  'Η συνταγή της ημέρας. Πατάτες, βούτυρο, γάλα. Όπως χθες. Όπως αύριο.',
  'Ώρα για γυμναστική. Όρθιοι, μέχρι το ψυγείο, και πίσω. Τρία σετ.',
  'Ένας γείτονας μας ζήτησε να το χαμηλώσουμε. Το επόμενο είναι για εκείνον.',
  'Μας ζητήσατε κάτι καινούργιο. Το πιο καινούργιο από τα κλασικά μας είναι του 1888.',
  'Το ωροσκόπιο. Σήμερα όλα τα ζώδια θα ορκίζονται ότι ήταν άουτ.',
  'Μικρές αγγελίες. Πωλείται ρακέτα. Φταίει για όλα.',
  'Μια αφιέρωση, από το δεύτερο σερβίς στο πρώτο. Πάντα εδώ για σένα.',
  'Ο καιρός στο γήπεδο. Αέρας, αλλά μόνο όταν σερβίρετε εσείς.',
  'Οδηγίες προς τους ακροατές. Αν σας αρέσει αυτό που ακούτε, κουνήστε το κεφάλι. Δεν σας βλέπουμε, αλλά το νιώθουμε.',
)

_GREEK = re.compile('[\u0370-\u03ff\u1f00-\u1fff]+')


def read_out(line, lang):
  """A line as a voice of that language can say it: a Greek name has the letters of the others."""
  return _GREEK.sub(lambda word: greek.shown(word[0], lang), line)


def files():
  """{the name of a file: its seconds (s), its mark, and of a song its pace and how loud each part
  of it is}, as bin/radio_songs.mjs has written them."""
  global _files
  if _files is None:
    with open(os.path.join(HERE, 'station_files.json'), encoding='utf-8') as written:
      _files = json.load(written)
  return _files


_files = None


def address(name):
  """A browser keeps a file for a year, so one that was played again has another address."""
  return '/p/radio/%s.mp3?%s' % (name, files()[name]['mark'])


def year_of(song):
  """What the sleeve of a record says: its year, what is known of that, or that it was always there."""
  found = re.search(r'\b1\d{3}\b', song.by)
  if found:
    return found[0]
  return '17??' if 'αιώνας' in song.by else '∞'
