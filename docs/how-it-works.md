# How it works

The same with pictures is on the site: [the guide](https://poures.club/guide/).

## The clubs

The site is one crew with many clubs. A member can be in as many as they like.
Tennis always comes first; the rest are the undercard.

| Club | What it has |
| --- | --- |
| Tennis | ranking, matches, live broadcasts, head-to-heads, records, bets, Slams, the Race |
| Poker | live nights on everybody's phone, an Elo ranking and records. It is underground: all of it is for its members only, the rest of the crew gets as far as the pub upstairs, with its paper and the characters they are out there, and whoever isn't signed in doesn't hear of it |
| Chess | games between members on chess.com, refreshed every week |
| Marathon, Cycling | rankings of the members' personal records, from their watches |
| Trails | trail runs, hikes and mountains, from the same watches: who climbed the most, and how high each of us has been |
| Snow | skis and snowboards in one club: who is on the lift, when we go, and the mountains |
| Agents | a page for the ones who play with AI, by invitation only |
| Bulldogs | the regulars of a pub: who is in tonight, who eats or has a coffee next door, and a beer mat from every evening. Which pub it is, only they know |
| Studio | a record label: the bands that we produce, each with everything that it has ever recorded, whole, and its tour |
| Warcraft III | where it all started, in 2002 |

Some more are only a name so far: padel, beach volley, 3 on 3.

## Who is who

| | Who they are | What they can do |
| --- | --- | --- |
| Visitor | not signed in | look at everything that is public |
| Fan | joined the fan club, or came to watch a live match | the same, with more of it (see below), and add a photo of a match that they watched live once they sign in |
| New user | signed in, and in no club yet | the same, starting from the lobby: every club but Poker, with whoever is first in it and one tap that asks for it. Whatever they are a fan of, this is where they start |
| Member | in a club | see what is only for the crew too, like the birthdays and Panta Rhei |
| Player | a member of the Tennis club | log matches, bet, enter Slams, play for any country |
| Captain | one per club | run that club: who gets in, its members, its events, a message to everybody |
| Founder | was there at the start | whatever a captain can, in every club (in Poker, once they are in it, and without the back door and the bin) |
| Admin | runs the site: at least two, never more than three | everything in [admin.md](admin.md) |
| Team, from outside | not in the crew: behind a player with a contract, or on the list and looking for one | watch, starting from a page of their own, build their own profile, and ask a player for a seat in their box once they have the diploma of the Academy |

**A founder always signs as one.** The Founder tag is on their page for good, and what they
send to somebody else's club says that it's from a founder. Each of them also has a small
badge of their own: what they were in 2002, what they are now, and a potato that says the same
two things with its skin and its outfit. A marathon under three hours is one more line on it.
Nobody types it, it follows what they run and the clubs that they are in. From 1 February 2027
each of them can turn off their own.

Sign-in is with Google only, and it puts nobody in a club. **Getting into one takes two:**
whoever wants in, and whoever has the club.

- **You ask**, with one tap in the lobby, on the page of the club, on your profile or at the
  end of the tour. Its captain hears it on the phone, sees everybody who is at the door in one
  list, and says yes or no to each. You hear the answer. After a no you can ask again in a
  week.
- **Or they call you**, from the same page, and you say yes or no. A no changes nothing. The
  captain's own call needs only your yes. The founders and the admins can call you too, and
  answer in the captain's place. For Marathon and Cycling the owner of the Academy is as good
  as the captain, and can also call somebody who isn't on the site yet.
- **There is no other way in.** Nobody is put in a club, nobody answers for themselves, and
  a watch opens nothing: its records come after. While a club has no captain, its door is for
  the founders and the admins.

**There is one lobby for all the clubs**, and whoever is new starts from it. It is a shelter in
the mountains that follows the season: outside its window there is snow, blossom, sun on the lake
or leaves that fall, and inside a tree at Christmas.

- **The TV on its wall plays Poures TV**, and shows you what you may see of it everywhere else.
- **The sofa is for hanging out.** Nobody is on it by themselves. One tap sits you down, and then
  whoever has an account sees your name and photo, with a light while you are there. Another tap
  takes you off it, and so does a week, or the club that lets you in. A visitor hears only how
  many you are.
- **The reception** says where you are, and the support is one tap away.
- **Every club has a door**, with whoever is first in it, and one tap knocks.

It is at `/lobby/` for everybody, so the crew can go and sit with the new ones.

Two of them are special:

- **Tennis** is the ranking. Whoever is in it can play, bet and enter Slams, and their first win
  gives them a place on it. Whoever leaves keeps their
  history, and their page says "Retired".
- **Agents** is by invitation only. Any of its members can call you, and after your yes the
  captain has the last word.

A club can also be locked, in `LOCKED` in `main/clubs.py`: then nobody asks for it, and it
only calls.

## Who runs what

A branch is a part of the site that somebody runs without being an admin: a club and its
captain, Poures TV and its director, Stoixismash, the World Championship of chess, the runners
of the Academy. The admins give each one to one member, move it and take it back, in
Admin > Departments. While nobody has it, they run it.

- **The club plays a company,** and all of it is one tree. Whoever runs the site is its CEO, with
  the admins and the founders next to them, and every branch is a department with one seat. It
  says who has it, what they are called and what it is for, and the free ones are there too.
- **Over all of them are the statutes,** one big sheet of paper on `/statutes/`: who we are, how a
  seat is given and taken back, and who decides what. They are a joke with nothing new in it: an
  article says what the site does already.
- **The crew finds who is who** on `/organization/`, from the page of the clubs and from the foot
  of every page, and each seat leads to the page of its department. Whoever isn't signed in has
  to be first, and the lobby doesn't have it. The admins have the same tree in
  Admin > Departments, with the contract on every seat.
- **The founders have a wall,** behind the small frame next to their names on the tree. There is a
  share for each of them, and every one is number 1. It has the potato of their badge and a
  coupon for every year, and it is worth a laugh. A founder finds their own first, and can print
  it.
- **Every club has a back door on its page**, into the room that it is run from, and so has
  Poures TV. Only whoever runs it and the admins have the key. The founders have theirs on the
  page of all the clubs, and so do the clubs without a page of their own.
- **Whoever gets something to run hears it ten minutes later**, and until then one tap takes
  it back as if nothing had happened. That goes for a captain who hands the club over to
  another of its members too, and for a poker night that gets another host, who hears it
  sooner when they are about to play.
- **It starts with a short training**, on one page that goes down with the thumb: the
  notifications on their phone, and one or two things to try on somebody made up, so nothing
  can go wrong. After each step they say "I did it", or "I didn't get it", and then somebody
  explains.
- **The last step is their contract,** one sheet of paper with the rules of the branch: what
  they can do, what isn't theirs, and what we ask of them. It has a small print of its own,
  room for what they would like to do in the job, and nothing about money. The CEO has signed
  already, and with the second signature the seal of the club goes on.
- **Their signature opens the back door**, and everything in their hands with it. Until then
  nobody else sees whose it is going to be, whoever runs it while it is nobody's goes on
  running it, and a line on top of the site says how far they are and what comes next. One tap
  puts it off for the day.
- **Whoever had something to run before there were contracts is only asked to sign,** with the
  same line on top of the site. Everything stays open for them, their phone doesn't ring for it,
  and the steps are there to try if they like.
- **The CEO signs too,** for the seat on top and for whatever they run themselves. Nobody makes a
  deal with themselves, so there it is another admin who signs for the club, whoever is first.
  The admins have one contract for all of them, with a line for each.
- **Or they say "No, thanks".** They have ten minutes to change their mind, and then it is
  nobody's again.
- **There is a contract on every seat, for good.** It is blank while the job is free. For whoever
  has it, it stays one tap away for as long as it is theirs, in the room and in the menu of
  their account. When a rule changes they sign again: what is new in it has a mark, and nothing
  closes in the meantime.
- **With the signature comes a business card,** next to the contract: their name, the job and the
  address of their page, on a picture to hand out from the phone.
- **The admins have it ready to send**, as a link that opens only for that member.
- **Every contract goes around closed**, whatever it is for: a job, a seat in a box, the list, the
  team of the Academy, its diploma, another club, the roster of Stoixismash. In a chat its link is
  a folder with the name on it blacked out, and it doesn't say what is in there, who sends it or
  whose it is. Whoever opens one that needs an account, and isn't signed in, finds the same folder
  with one button, and the contract comes right after it.
- **Open positions** are on `/jobs/`, and the page of the clubs leads there while there is
  one. Whoever may have it says "I want it", with a few words or with none, and anybody in the
  crew can say what else they would like to run. The answer is a line, or the contract.
- **In the room there is a box to talk to the one who runs the site:** what is missing,
  what happened. It rings on the phone, and an answer comes back. It stays between the two
  of them.
- **When something waits for them there,** one sign in the bar on top of the site says how
  many things there are and leads straight to them. It goes away when they are done. The
  phone says it once, with everything in one notification.

## The support

Stuck somewhere? **Support** is in the menu, at the foot of every page and on every page that
didn't work. The club's potato picks up an old phone, and a person answers.

- **Anybody can call**, with an account or without one. Whoever is here for the first time
  picks a language with one tap. Then there are the keys of the phone, a club each and 0 for
  everything else, and a line to write on. The key is up to them, and so is the name of a
  visitor. The Agents write a prompt, and everybody else simple words.
- **It knows who calls.** The display says since when a member is with us, their clubs and how
  many times they have called, and for somebody in the lobby since which day and at which doors
  they wait. Whoever answers has the same in front of them, with everything else that they
  have asked.
- **All of it is kept.** A member finds whatever they have ever asked. For a visitor the
  browser remembers the last few, their address opens on any other phone too, and once they
  sign in they are theirs. Without an account they go sixty days after they are solved.
- **Whoever has the support answers.** It is a branch like the others, so while nobody has it,
  that is the admins, and a card next to the phone says when it is an open position. They hear it a minute later, and until then one tap takes back what was
  said. The members go first, and then whoever has waited longer. Whoever still waits after a
  day is on the phones of the admins again.
- **The answer finds you.** It rings on the phone of a member, and on the one of a visitor who
  says yes to it, and a headset on top of every page has it until it is read. Each of the two
  sees when the other one has read it, and when they are writing.
- **Either of the two says that it is solved**, and so does a week without a word after an
  answer. One more word opens it again.
- **What is about Poker stays among its members**, on both sides of the line.

## Ten thoughts

The one who runs the site can ask somebody in the crew what they think of it: ten thoughts, in
a week.

- **They have a box, and it asks something easy**, another thing every time. What they write
  can be about anything. A list with a dash in front of each line is as many thoughts as it
  has.
- **All ten at once, or a few at a time.** How many are left is on top of every page, and on a
  day without one their phone says so at seven in the evening. After the tenth, or after the
  week, nothing reminds them any more, and the box stays open.
- **A potato wakes up with each of them,** and ten potatoes make a mash.
- **It stays between the two of them.** What they say rings on one phone, and an answer, or
  just a thumbs up, on the other.

## The tennis ranking

It's the classic Elo of chess with two rules of our own:

- Everyone starts at 1500, and K is 32.
- **You have to beat somebody to get in.** Until their first win a new player is under the
  ranking, one win away: their matches count and their Elo moves, but they have no number. A
  draw is not a win. Whoever played before 2027 is in already.
- **Every set counts.** A 2-1 is two wins and a loss. A 1-1 is fine too.
- **A whole day is rated at once**, with the Elo everyone had that morning. The
  order of the matches doesn't matter.
- After 60 days without a match a player is inactive until they play again.
  Their Elo stays.
- The two players, or whoever logged the match, can fix it for 3 days. After
  that, only an admin.
- **A match has room for one photo from each person who was there:** the two
  players, any member who watched, and a tennis fan who saw it live. They add it
  whenever they like, and everybody sees it. Did a player forget? Their homepage
  says so for 3 days, and their phone once, the day after the match was logged.
- **It has a press conference too.** The reporter of Poures TV asks each of the two
  one question, by how it went for them and what it was for, and one line answers it.
  Nobody has to and nobody is reminded. Everybody reads it, and they can change it or
  take it back.
- **The story of a match is the front page of The Potato,** the club's own newspaper: a
  headline from how it went, a little cheeky, the photos, the score and what the two
  told the press. What there isn't leaves its room to the rest, so a match with nothing
  but its score fills the page as well. The same picture is good for a story and for a
  post.
- **Under its name the newspaper says what the match was for:** the Slam and its stage,
  or the tournament of a day with more than two players, and the bet that it counted
  for, with the sets that each of the two still needed after it. A final and the match
  that settles a bet are a special edition. The money of the others is never on it.

Matches are the only truth. Change an old one and everything after it is
worked out again. The rules on court are on the site, at `/rules/`.

## Live matches

Two of the players are on court, and everybody else is in the stands. Any member can
open the match on their phone, also from the form for a new match: "now" is next to
"today", and what they fill in is how it stands. Anybody watches, with no account: from the
small TV in the header of every page, which has the score while they play, from `/tv/`, or
with the QR code. In the ranking whoever is on court has a ball on their face.

1. **The score.** There are three ways to keep it: point by point, game by game or set
   by set, always in the order they were played. Anybody can switch between them in the
   middle of a match. With somebody in the umpire's chair it is usually the points, and
   the two on their own tap once, when they change ends or after a set. Only who won it
   counts: there is no first and second serve, and there are no aces.
2. **Who keeps it.** The two players, the umpire, whoever opened the match and whoever
   runs Tennis, each from their own phone: right under the broadcast, or on a page with
   big buttons and nothing else. One line there always says what to tap next. Every
   other player of the ranking can help, from a quiet button under the broadcast or from
   the TV in the header, and nobody has to ask or to answer. When two people tap the same
   point it counts once, and the page says who helped.
3. **The umpire.** One of the two players says who it is, or whoever runs Tennis. A
   member hears on the phone that the chair is theirs, and has nothing to accept.
   Somebody who isn't on the site gets it with a QR code, or in a message on WhatsApp.
   Every other player of the ranking can also just sit down, in an empty chair or in the
   place of whoever is in it. The umpire leaves at any moment: somebody else takes the
   chair, or the score goes back to the two. They only keep the score: the players still
   call their own lines.
4. **Asleep in the chair.** When nobody has counted for a while, a slow clap starts in
   the stands. Whoever watches can join in, the phone of the umpire claps as well, and a
   notification asks them what the score is. Whoever can help writes it for them.
5. **Mistakes.** One tap takes back the last one, whoever made it, and another puts it
   back. The score also goes in by hand, after a few games that nobody counted or for a
   match that was on already. When it is over it can still be put right: by its players
   for as long as any other match, and by whoever runs Tennis at any time. The ranking
   and the Slam follow.
6. **The clock.** Five minutes to warm up, one at every change of ends, three after a
   set. The clocks tell the time and nothing more.
7. **The broadcast.** The court with the two on it, who serves, break, set and match
   points, which deuce it is, the statistics and the chances of each from their Elo. In
   a break the screens change by themselves, and on a TV they fill it. When nobody is
   in the chair, the club's potato is. Tennis has no half-time, so the channel made one:
   the break after the first set can have a band on the court, silent until you tap its
   song.
8. **The stands.** Whoever watches takes a seat. Members see the names, on the
   picture under the eye and in the list below it, and everybody else only how many they
   are. If they aren't in the Tennis club they are a **tennis fan** from then on, with a
   ticket, a number and a scarf (see "The fan club"). The team of a player hears that they are
   on court, and has their box.
9. **The end.** The finished sets become a normal match, for the ranking, a bet or a
   Slam like any other. The broadcast stays, as it was counted. If it ended too early,
   one tap of a player and it goes on.
10. **Forgotten.** After half an hour without a tap a match closes by itself, whatever the
    score is. It is off the air and nothing is saved yet, and a notification asks the two if
    they still play. The next tap on the score puts it on again, from where it was. After
    three hours without one it is over, or cancelled if they never started. If somebody
    writes down later how it went, that is what counts, and it counts once. Until then it
    waits for the admins, in Admin > Forgotten matches: who tapped last, when it closed,
    whose phone rang.
11. **Live or over.** Whoever runs Tennis has a switch for it on every live match, however
    long ago it was. A match that was only written down can go live too: with one tap of its
    players for the first three hours, and of an admin at any time. If nobody counts
    anything, the other side of the switch leaves it as it was.
12. **Deleted.** Whoever runs Tennis can delete a live match, on the air or long over, and
    the two players one of theirs until it has a finished set. All that it counted for goes
    with it: the result, the Elo, the Slam and the bets. A result that was there before it went
    live stays, as it was then. One tap does it, and one more brings everything back. Later that
    is up to the admins, for 30 days, in Admin > Forgotten matches. Whoever was watching goes on
    to Poures TV.
13. **The pictures.** Anybody can publish the match as it is at that moment, as a story
    or a post, and afterwards the final score with who won in front. It is the front page
    instead when the match was for a bet, or once somebody adds a photo or talks to the
    press. The link has a poster of the two, and the score only once it is final.
14. **Virtual.** To try all of this together with nobody on court, whoever runs Tennis starts a
    match that plays itself, from the page that opens a live one: two of the ranking, by chance,
    in the final of a Slam, for 5, 15 or 40 minutes. Everybody has it where they have any other
    match, on their phones too, and can bet on it, and everywhere it says VIRTUAL. It counts
    nowhere, a real match comes before it, and there is one at a time. The next one takes it
    away with every bet on it, and so do three hours after its end.

## The fan club

For whoever doesn't play and wants to see all of it: the **Poures Fan Club**, at `/fans/`. The
clubs have a door that somebody has to open. This one has gates, and anybody walks in with one
tap, with an account or without one. A fan is a member of nothing and never on the ranking.

1. **It has a gate for each section.** Gate 40 is for the tennis, as in 40–0, and Gate 42 for
   the runs, the rides and the mountains that come from our watches, as the kilometres of a
   marathon. Gate 45 is for the bands of the Studio, as the turns of a single. Somebody can be in
   all of them. The tap is on the homepage, in the lobby and on the page of each of those clubs
   too, and whoever watches a live match comes in through Gate 40 by themselves.
2. **One crowd.** From the outside they are all in the same stand, mixed, with their scarves next
   to each other and one number for how many they are. The members see who came in through which
   gate.
3. **The number.** Everybody gets one, in the order they came, and it is theirs for good, also
   if they leave and come back. Their browser remembers it, and once they sign in they have it
   on every phone, with a card and a line on their page. No. 1 is in gold.
4. **The TV in the header is never empty for them.** While nobody plays it has the last result,
   with the games of every set if somebody kept the score live, the last record of the watches, or
   the last thing from a band, whichever is newest. A tap opens it.
5. **Their phone rings**, if they turn that on: when a match begins, on the last set and with
   the result of every match, live or not. For the records and the bands it is once in the morning,
   by their own clock: every record that is new, and every concert, a week before it.
6. **A fan of the tennis** starts with 400 of the free chips, and sees how long it is until the
   next draw.
7. **They start in the lobby**, with an account and no club, as anybody new does.
8. **A scarf** in the colours of the section: on their card, and on them in the stands of a live
   match.
9. **An idol.** They pick one of those that they came to see, and another one whenever they like.
   The page of that one has the stand with all that came for them. A tap there is also a way in:
   through the right gate, and for them. When a match of theirs begins, the phone says that it is
   their idol.
10. **Their bands**, as many as they like. The page of a band has its own stand, and a tap there is
    a way in as well. With none picked they hear of all of them.
11. **Whoever is in one of those clubs isn't a fan of it.** The fans came to see them, and
    the page says so. The members see who the fans are, and everybody else how many.

The rules are on top of `main/fans.py`.

## Poures TV

The crew's own channel, at `/tv/`. It's on all day, for everybody, and it is the first
thing on the front page for whoever visits.

There is a small TV in the header of every page too, and one tap turns the channel on. While
a match is played its screen has the score, and while the Poker club has a night on, its
members see the numbers of that one: who is still in, the blinds, the clock. There is no name
and no money on it, because somebody else can be looking. A tap leads to what is on. Whoever
could be on the court themselves is asked first where they are, on the court to keep the score
or on the couch, but not the two who play, nor whoever is counting already. When nothing is on,
a computer says next to it what the channel has at this hour, and a fan has the last result, the
last record or the last thing from a band on it.

1. **A match comes first.** It is always on the first channel, Poures Live, which turns to it by
   itself when it starts, and with two on at once, to the one with more people in the stands. The
   winner stays on for three minutes, and then the programme goes on.
2. **There are six channels**, and no more. Between two matches Poures Live has tennis before
   anything else, and Poures TV 2 has everything else: the other clubs, trailers of films that
   nobody has made, and teleshopping, most of it at three in the morning. One is for small
   children, one has only music, and Poures Ads has only trailers and ads, for a second screen or
   for whoever has had enough of what is live. The crew has one more for itself.
3. **It changes channel by itself**, so it can be on in a room for a whole evening and nobody
   has to do anything. Every four minutes or so, when a show ends, it turns to the next channel.
   The shows and the ads that this screen hasn't had for longest come first. It never leaves a
   match, and when one starts it comes back from wherever it is. It doesn't go to the channel of
   the kids, to the one with the music or to the one with the ads, and it doesn't leave them
   either. Whoever turns it to another channel stays there, until nobody has touched it for an
   hour. One button starts it and stops it.
4. **It has very few buttons.** Skip the ads, ask for more of them, or see it bigger or in a
   small window. For anything else they turn to another channel, and whoever has had too much
   tennis does it with one tap. Their own browser remembers which one they like.
5. **On a computer it goes out of the browser**, into a small window that stays on top of
   everything else while they work, and they put it wherever they like. The channels turn in
   there too. A match that starts comes on by itself, with a score to read from the corner of
   an eye. What they tap in it opens in the browser, and until they bring it back the screen on
   the page is empty, so nobody counts as two. Safari has nothing that stays on top: there it
   is a small window like any other.
6. **A huge screen has an address of its own**, `/big/`, short enough to type with the remote
   of a TV. Nobody can touch such a screen, so there is nothing on it but the picture, and one
   button that fills the screen, gives Poures MTV its sound and goes away with the first press.
   It can stay on for days: it turns to a match by itself, goes on without a signal, takes a new
   version of the site between two shows, and moves by a few pixels now and then so that nothing
   stays on the glass. Next to the button is a code, and whoever scans it has the remote on their
   phone: every channel that is for everybody, and for whoever plays in a poker night or runs
   it, [that night](#poker-nights).
7. **What is on is up to the hour**, and it is the hour of whoever watches: breakfast is at
   breakfast everywhere. After midnight there is the week that was, and more ads than at any
   other hour. What comes back comes back at the same time: a whole match at four, what the next
   one can end at seven, the news at eight, the final of a Slam at ten, and on Sunday evening
   all of the week. Only a big night of the poker club changes that: for the crew the last three
   hours before it belong to it, and they go on until somebody deals.
8. **It has bells**, and one tap is all there is to them, with an account or without one. The
   one next to the name of a channel rings for the best of it: on the first one, when a match
   starts and on Sunday evening. Every show with an hour of its own has one as well, and so has
   a live match, which rings after every set and at the end. A show rings at its hour, by the
   clock of whoever hears it, and only with something that they haven't heard: who played, what
   the next match can decide, where the band plays next. Of an old match that is on it says who
   is in it, and not who won. Nobody hears the same thing twice: not whoever is watching, not
   the two on court, and not a member whose own notifications have said it already.
9. **The shows are news, or jokes that nobody can take for news.** The results, what the two
   said after the match, where every bet stands and who has paid, where everybody gets ready
   for the Finals and with whom, the last moves of a game of chess. The paparazzi know what
   the site does, and for how long you have been on your sofa. A show with nothing to tell
   isn't on, and the others close the gap.
10. **When nobody plays, the crazy ones are on**, and the public figures. The first are a face
    in black and white, as big as the screen, with what they did in lights: two marathons in
    one go, more climb on a bike than Olympus has, a win that nobody expected, a game of chess
    that takes months. Whoever has run a marathon under three hours comes first. The clock
    runs its last seconds, and at the finish line they get their colours back. The others
    change every day. A public figure is on a billboard over a street at night, with a crowd of
    potatoes in front of it, and a tap opens their page.
11. **Every second break ends with a work of art**, for no reason at all, and that is what the
    line under it says. It is on from so close that nobody knows what it is, so whoever sits at
    the table can guess, and then the camera goes back until all of it hangs on a wall with its
    label. The first one is ours: a potato whose strokes change places until it looks like
    something Picasso would have painted. A few together are a show, at the hours when people
    sit around a table. No painting comes twice before all of them have been on, and then the
    ones from longest ago come first. While the TV is on, the screen that it is on doesn't go
    to sleep.
12. **The other breaks end with something by chance.** A match of long ago, and the score is
    covered until somebody has said who won. The ranking as it was on some old day, for whoever
    goes back in time. A board of ours, one move before the mate. A question for a lot of
    potatoes. A face that comes out of six dots, a number that nobody has asked for, a page of
    teletext with what we played on a day that everybody has forgotten, or a slot machine that
    says who should play whom. There are others every few minutes, and none of them comes twice
    on the same screen before the rest have been on. A few of a kind together are a show: the
    quiz, the teletext for whoever fell asleep in front of it, the stars. Where only one of the
    two has a name, it is the one who won.
13. **It gets ready for the next Slam.** While a draw is ahead there is a clock over its city, and
    a potato with a turban that knows who will win: somebody else every time, so it can't be
    wrong. On the board of the airport are the Slams of the year, and the ones that aren't on the
    site yet are late, each for a reason of its own. The potato went early, to find a place at the
    front, and it writes postcards. It is all on the page of the Slam as well, and nobody knows
    who plays whom before the draw.
14. **When there is a Grand Slam out there, it says so.** For as long as one is on, and for some
    days after somebody wins it, one of the ads is real: how many days are left, or who won. It has
    a mark that nothing else has, REAL LIFE, in the corner and across the whole picture. It says
    where we have read it, and a tap opens that page. It is only an aside, once an hour at most
    and after our own news along the bottom, and it is in no show.
15. **It is dressed for what is on:** the Finals, or a Slam in the colours of its season. A
    red light in its corner says "Match point" for as long as the next match can end a bet, a
    Slam or the Finals.
16. **A Slam looks like the real one.** On clay it is in Paris and on grass in London, and on
    a hard court in Melbourne from the winter on, in New York from the summer on: the ground,
    the walls, the city behind the stand and the hat of the potato in the chair. The Poures
    Finals are in a dark arena with rings of light, and the crown that hangs in them comes
    down on whoever wins. The scoreboard, the homepage, the header and the pictures go with
    it, and so does a match that is played again. Any other one is on a normal court.
17. **A match can be played again**, from the first point to the last, once somebody has
    counted all of them. It takes some minutes, with a fast forward that lets go by itself
    when a set or the match is about to end. The finals of the Slams come first. The list of
    them doesn't say who won. A match without its points is never called a replay: it has a
    score, and that is news. Until there is one, two potatoes have that hour: they play a virtual
    match, with faults, breaks and tie-breaks as in a real one, and its numbers at every change of
    ends. Their court is in 3D, made of triangles and still under construction, and the screen says
    all the time that nothing of it is live. It is also at `/tv/virtual/`, at any time.
18. **The kids' channel** has a potato that dances, counts, hides and goes to bed before
    nine. There are no ads on it, no bets and nobody by name, nobody has to know how to read,
    and nothing asks them for anything. On the last day of the year it counts down to midnight
    every time that it is midnight somewhere, so whoever sleeps early has had a new year too.
19. **Poures MTV has music day and night**, as the music channels did when they still had some: a
    part of a song, never from its beginning, then five seconds with the sign of the channel, and
    the next one. The sign is an M of four french fries with TV on it in ketchup. It is of another
    material every time, and somebody else plays its five notes. Around the video there is a
    stage, a sofa with two potatoes who have an opinion, or a few true things about the song, each
    with whoever says so. Along the bottom run dedications, from vegetables to vegetables. The
    video is the one that the band has put on YouTube, and one tap opens all of it there.
    Everybody hears the same, until they go to the next song by themselves. The sound comes with a
    tap. It waits while nobody is there, and in the small window it goes on while they work.
20. **Whoever has a band can be on it**, for free, once the band has said yes. It gives its MP3s, or
    the videos that it has on YouTube. An MP3 has no picture, so the channel draws one: the record,
    the band, words that jump with the music. Whoever runs the channel has a studio, where a whole
    record finds its place by itself, because an MP3 says what it is called, which record it is from
    and in which year, and has the cover inside. The band picks a set, the stage or the sofa for
    example, and writes what the presenter says before it. The ads for it on the other channels are
    in the same set. A band can do all of this by itself, with no account: it gets a **pass** on
    WhatsApp, as at a concert, with its name on it by hand. The pass opens the page of that band,
    and there it drops its MP3s and says its yes. A new song can have a **world premiere**: all of
    it, from the first second to the last, for everybody at the same moment. Every channel counts
    down to that, and until then nobody hears it.
21. **The screen says how many are watching it right now**, to everybody: next to the clock,
    on the page, on a phone and on the whole screen. It is always the real number, so whoever
    is alone with it reads that it is a private screening. Somebody who has the channel and
    the page of the match open is one. The members see who as well, of the ones who have
    signed in, but not on the kids' channel. To everybody else they are a number.
22. **It has ratings.** The site keeps how many watched on each day, for how long, at what
    hour, and which channel, show and ad. A viewer is somebody who stayed for five seconds,
    once a day. It is how many and never who: a day is a handful of numbers. The admins have
    them on a page, with how many are watching each channel now.
23. **It runs by itself, and it has a director,** who decides what goes in and what stays out.
    In the control room every show and every ad has a small screen, a switch and how many
    watched it in the last seven days, and all the ratings are there too. A tap on the screen
    opens it big, and from there a show goes on the air at once, for everybody together.
    The director also picks what the first channel is dressed for, and which old match it plays.
    One tap leaves all of it to itself again. What a show says is news, so nobody writes it, and
    a match on court comes before the director too. Only Poures MTV has somebody of its own.
24. **The year changes in every club.** On New Year's Eve, two minutes before midnight, whatever
    is on stops, and the TV goes round the clubs with a few seconds in each, and in each of them
    the time runs out in its own way: match point, a flag that is about to fall, the last
    kilometre, a glass that fills up. Then all of them are on the screen together, with one more
    light for every second that is left, and for a minute each club says its wish. It is midnight
    when it is midnight where you are. A visitor goes round all of them but the closed one. On
    Poures MTV a giant potato comes down instead, as one does in Idaho, and once more when it is
    midnight over there.
25. **On the last evening of 2026 its news are from 1862.** A boy on a corner of old Manhattan
    shouts what The Five Potatoes Gazette has on its front page, the old year sends a telegram to
    the new one, and somebody lights a gas lamp for each year since 2002. The 25th waits for
    midnight. The city speaks English, with subtitles in the language of whoever watches. It is on
    between all the other shows and first along the bottom, and it goes off the air by itself when
    the year has changed over there as well.

### Its ads

1. **Every ad is news.** The place above yours on the ranking is a flat for sale, two rivals
   get the poster of a film, and the World Champion of chess has a throne. Every club with a
   page has its own. Nobody pays for them, and what they say is true.
2. **They are for whoever is watching**, from what the site knows already: which clubs
   they are in, how their last match went, who is on court. Each one says why you see
   it. What you skip comes later the next time and what you open comes sooner, and only
   your own browser remembers that.
3. **During a match** they play on a small TV in the corner, and in a break they take
   turns with the statistics on the big screen. With an umpire the small TV comes on now
   and then, because there is something new every minute. With nobody in the chair the
   score takes its time, so they never stop.
4. **An ad gives nothing away.** It says what whoever watches can find on the site
   anyway, and never money or an address, because a TV can hang on a wall. There are four
   exceptions. One is what is on the match on court (Stoixismash): whoever is in the
   Tennis club sees who has put how much on whom, the two who play too. Another is the
   dinner of a bet with paparazzi (Stoixismash too), and only as much of it as they want. Before
   a big night of the poker club all of the crew hears at what time it is and in whose house, and
   only the characters are in the ads, so nobody can tell who is coming. In its last hours they
   hear how many are, how many said no and how many haven't said a word, and never who. The
   bottles that are coming to the table stand on a shelf, so many of each, and nobody hears who
   brings them. And the shop says about how much a thing costs, where somebody sells it.
5. **There is music too.** A band puts its concerts on it, its songs, flyers with what it has
   to say, and sometimes a line on its blackboard, the same for everybody. The strips at the
   foot of a flyer have its Instagram, so you know whom to follow. A song is silent until you
   tap it. Then half a minute of it plays, and so does the next one that comes on, until you
   stop it. A poster without a day is a concert in another universe, and it says so. One with a
   day is real: come. It leads to the page of the tour, where one tap says that you're coming.
   Once the night is over the same tap says that you were there, also for the ones from before
   the site. Every night that you were at is on the back of your own T-shirt, which comes as a
   PDF for a print shop and as a story. Nobody has one before their first night.
6. **The shop has nothing to sell.** The things of the club come on one after the other on
   Poures TV 2, and now and then one of them between the shows: the T-shirt of the tour, the
   poster of the next draw and, for whoever is signed in, what a card table needs. "Buy now"
   means that a shop somewhere has it, and a tap opens our own page that says which one.
   "Coming soon" is for what isn't ready yet. The poster is free, and the T-shirt costs a night
   out.
7. **The pub has a blackboard outside its door.** Whoever may see the evenings of the Bulldogs
   reads the next one on it: when it is and why, and never who comes or where. Everybody else
   reads the special of the day, one for each day of the week, that no pub has ever had: a quiz
   with one question, or a ball game with a ball that is small and yellow.
8. **A few are real**, for what somebody of the club does for a living. They say what the
   company says on its own site, in a drawing of ours, with a stamp on it that this one is real.
   They say that it is of somebody from the club, and not of whom. A tap opens the site of the
   company, and the TV stays on.
9. **No. 1 is rich.** Six ads are filmed, and all six are about whoever is on top of the
   ranking. The first three have lights that come on one after the other: the perfume that they
   wear, with their photo next to the bottle, the car that they drive, and the cars that they
   give away. The car is a Pourcedes, and there is only one. Its name is the Elo of its driver,
   how fast it is comes from their matches, and whoever takes the first place takes the keys. The
   other ones are as big as a tennis ball. Everybody gets one for every match that they lose to
   No. 1, and the ad says how many are yours.
10. **No. 1 has shoes too.** The other three are loud, with a colour of its own for every shot.
    The shoes have the name of whoever wears them, a fry on the side, and they come in one size,
    which is 1. One ad counts the excuses: as many as the matches that somebody lost to No. 1.
    One has what everybody else sees of them, their prints on the clay, with the days that they
    have been on top. The last one is the wardrobe, with a pair for every win, and still nothing
    to wear.
11. **There is one good chair at the bar, and it is reserved** for whoever runs the channel. They
    sit in it with a glass of rum, filmed like the things of No. 1 and drawn like a comic: the
    browser makes the drawing out of the photo of their profile. What they are called is where
    they stand on the ranking. That is the chaser, with how far it is to the top, and the
    chairman for as long as nobody is above them.
12. **The places of the poker club are open all night, or nobody has ever opened them.** The ones
    that are set up have their name in neon on the roof, an arrow to the door, and what a taxi
    driver or the neighbour upstairs thought of it. The others are lost and abandoned, with
    boards on the windows and one letter of the sign that still tries. Whoever has one like that
    sees their own, and a tap opens the form that turns the lights on. They stand in the New York
    of the club, and nothing says where they really are.
13. **A few have nothing to say.** A company that sells excuses, the stars of the potato, what
    was left behind in the changing rooms, a picture that goes off by itself, and Fukitol, the
    pill for whoever lost again. It is half a tennis ball and half a potato, and it says on the
    screen that it isn't a medicine. They say something else every time.
14. **The summer camp speaks Spanish.** The one in Málaga has an ad for as long as the Academy is
    open, and it is in Spanish for everybody: the beach, the siesta, the sardines and a lot of
    tennis. It says to book early, so early that there are no days yet. A tap opens the page of
    the camp.

## Poures Radio

The same club for whoever has their hands full, at `/radio/`. It plays all day, for everybody, and
one tap turns it on.

1. **Everybody hears the same thing at the same moment.** What is on goes by the clock, so nobody is
   behind or ahead, and whoever turns it off and on again is where all the others are.
2. **It plays what has turned a hundred**, from a song that was written on a tombstone almost
   two thousand years ago to one from 1888, and never as it was: there is techno, drum & bass,
   italo disco and a belly dance. The remixes are ours. No song comes again before three others.
   In between come **the bands of the [Studio](#the-studio)**, up to six of their songs in an hour
   and each from its start to its end. The voice says who they are and when they play next.
3. **On the hour there are pips and the news**: what happened in the clubs, as any visitor would
   find it on the site, with the next concerts of the bands. Between two songs somebody at the
   microphone says what comes next, and before that one more piece of news or something that isn't
   true at all. While a match is being played live, the score comes before everything else.
4. **The voice is the one of their phone**, in the language that they have the site in, and in
   English when the phone can't speak that one. What it says is written next to the potato as well,
   and one button leaves only the music.
5. **It goes on** on every other page, with a small bar at the bottom, and with the screen of the
   phone locked. It stops when they stop it, or when they put on anything else with music.

## Stoixismash

Every bet is here, on one page: `/stoixismash/`. You bet on your own sets for a dinner, or
on somebody else's live match for euros or free chips.

| You bet | On | With | Who may |
| --- | --- | --- | --- |
| a dinner | yourself, against the other one | a player | players |
| euros | a live match of two others | a player who says yes | players |
| free chips | a live match of two others | the house | everybody |

On top is the one thing to do now. While a match is on that you may put euros on, it is that
match. Otherwise a player finds the players to bet a dinner with. The other ways to pay are
one tap away. Below is one list with every bet, whatever it is for: first what waits for you,
then what is on, then what is over, and the pictures of the dinners at the end. The dinners
are the big bets, so they come before the euros, on bigger tickets. The first bet of all is
No. 1 and stays at the top, also once it's over. Whoever isn't in tennis sees neither the
dinners nor the euros.

**The odds of a dinner.** While it isn't decided, a dinner shows the chances of the two to
get to their number first. They come from the Elo and the sets that each still needs, so they
move with every match of theirs.

**On Poures TV** every big bet that isn't finished has an ad of its own, and all of them
together a show: the two, the score, the odds, the restaurant, and for how many days nobody has
finished it. The more days, the more the TV pushes them. Stoixismash has ads too, which make
fun of betting companies. Whoever doesn't see the bets on the site sees none of this.

### A dinner

Any player can bet with any other, always for the same thing: a dinner for two
in town, for close to 100 € and never more. Whoever wins pays, and whoever loses
leaves the tip.

1. **The offer.** How many more sets each has to win against the other, and
   where they eat: four kinds of food, three restaurants for each. The site
   starts with numbers that are even for the two. A meat dinner has a rule of its
   own: whoever loses also cuts the first bite for the winner.
2. **The answer.** Yes, another offer, or Κότα (chicken), which everybody sees
   for a week. An offer that nobody answers goes away after a week.
3. **It's on** once the Tennis captain or an admin sets it. When one of the two
   is that already, the yes is enough. That is day 1, and its page counts them.
4. **The sets decide.** Only the ones against each other, from the matches. There
   is no deadline. Whoever leaves a set that has started has lost it, whatever
   the reason.
5. **Nobody backs out.** Only an offer without an answer can be taken back. Whoever
   comes off the ranking while a bet is on has lost it. Back on it the same day, it
   was a mistake, and the bet goes on. An admin can delete a bet that was a
   mistake, but never one of their own.
6. **It's over** with the match that takes one of them to their number. The bet
   keeps the score and the date of that day, whatever they play afterwards.
7. **The dinner runs itself.** From here the club is the maître. It asks everybody at the
   table one thing, what they drink: wine, beer or no alcohol. The two also say whom they
   invite, when it is, that they called the restaurant, and if they want paparazzi. Its page
   asks for one thing at a time, and the phones hear what they need to.
8. **Who comes.** The two can invite as soon as the bet is over, before the dinner has a
   day. A member is a tap on a face. Somebody who isn't on the site is typed in, or picked
   from Google Contacts, and gets a link of their own, which opens this dinner and nothing
   else. Every other member may ask to come, and one of the two says yes or no. For a
   guest, the drink is the yes. There are eight places next to the two.
9. **The order.** A whole dinner for as many as come, at about 50 € each, with what each
   of them drinks. The two can change it. The waiter opens it from a QR code and sees only
   what to bring: no prices, and nothing about the bet. Whatever somebody adds later shows
   up there at once, on a ticket with the time.
10. **The bill.** One of the two types one number, the waiter's, and everybody at the table
    sees the names with what each one puts. They can correct it, or take it back. Whoever won
    pays for the two of them, up to 100 €. Whoever lost leaves the tip: 10, 20 or 30%, with a
    bit more to make the total round. They also pay what the two had over the 100 €, if there
    is any. Every guest pays for themselves: a part of the food, and what they drank. And
    whoever feels like it takes the whole bill with one tap. For the waiter it's one payment:
    the QR code now has only the total, with the tip in it and no names. Whoever won collects
    the money and pays, or whoever took the whole bill.
11. **The paparazzi.** With a yes of both of the two their dinner is on Poures TV, for
    everybody: which day, where, and who is said to come. A guest is there by name only with
    a yes of their own. The rest are unknown faces in dark glasses. With one no there is only
    a blurry photo and "no comment", which says nothing of who or where. They are asked before
    the dinner and again when it starts, and they can change their mind. It's on from the day
    before until the day after.
12. **The picture.** One of the dinner, as a Polaroid, is the last thing of a bet.
    One of the two adds it, or whoever sets the bets. Until then a dark one says
    who owes the dinner and for how many days. `/stoixismash/` has them all on a wall.

**On top of the tennis page** there is always one bet that isn't finished: the
dinner that is owed the longest, or else the last bet that was set. It stays until
the dinner is done, and for a day more with the picture. After more than a week
without the dinner the days are in big red lights, unless it has a date.

**Two people have one bet at a time.** They finish it, dinner and all, before the
next one.

A player can have two offers waiting. The restaurants, with their phones, the
dishes, the drinks and the prices, are in `main/bet_places.py`.

### A live match

Who wins a match that is live. Anybody can play with free chips, without an account too, and
whoever is in the Tennis club can also put money on it with each other. Never the two who play
that match. Everybody else sees no euros, and can't be asked.

**Free chips**

1. **Everybody gets 100,** and a fan of the tennis 400. They play against the house: a tap on
   whoever wins, how many chips, and it's on. The till and the chances are the same as for the
   euros. Whoever runs out gets 100 more. They are the chips of the poker nights: red 25, white
   and blue 100, green 500, black 1000.
2. **They are only for play.** Chips are never bought or sold, and never turn into money.
3. **The roster.** Whoever makes an account can sign a contract. When the owner signs it too,
   it is as if they had started with 1000, and their name is on the table of who has the most.
   The members are on it already. It doesn't open the euros to anybody.
4. **The control room** at `/stoixismash/office/` is for the owner and the admins: until
   when in a match the bets are open, who waits for a signature, what is on each match, and everybody who is on the roster or off it.
   Whoever comes off it plays on like a visitor, a member too.

The way in is under every live match and on Poures TV. The rules are on top of
`main/chips.py`.

**Euros, between players**

1. **The till opens with the match** and closes with the end of its first set. No live match,
   no bets. The owner can make that the middle of the first set, or leave it open for as long
   as neither of the two is almost sure to win, at more than 95%. It's the same for the chips.
   What nobody has said yes to by then goes no further.
2. **Say who wins.** The match is a court from above: tap the half of
   whoever wins, say how many euros, and pick a friend for the other half. It starts at
   10 €.
3. **The site works out the rest,** from the chances of the two by their Elo and by the
   score so far, the same that the broadcast shows: 10 € on somebody with 33% are against
   20 €. So whoever is with the underdog always puts in less. Nobody puts in more than
   100 €.
4. **The friend says yes or no.** Until then only the two of them see it, and what the
   friend puts in follows the score. The yes locks the amounts, and nobody backs out.
5. **The match decides, and the winner takes it all.** When the underdog wins, the coupon
   gets a big red stamp: a surprise. After a draw everybody keeps their own, and also when
   the match is never saved.
6. **One bet, not many:** somebody has one coupon on a match, and two people have one
   with each other at a time.
7. **Off the tour the bets are as real.** Only the match counts for nothing, so its coupons say
   OFF TOUR and the pages of the tour don't have them. If the Elo doesn't know one of the two,
   like a guest, they start at 50–50, and the score does the rest. A dinner counts only the sets
   of the tour.
8. **On a virtual match nobody owes anything,** so every member bets euros on it, whatever their
   club is. A friend who hasn't answered after half a minute is in, so nobody waits, and
   somebody can try it alone. Nothing of it counts together with the real ones, the chips
   neither.
9. **It has an owner,** one member that an admin picks in Admin > Departments. Their name is at
   the end of the page, and they can delete a coupon of a live match that was a mistake, like an admin,
   unless they are on it. The control room is theirs, and nothing else in the admin.

The page ends like the one of a betting company, and says there that it isn't one. The two
sides to tap are on everybody's homepage, on the page of the live match and under Poures
TV, which also has an ad for whoever hasn't bet yet, and one with everything that is on the
match.

No money goes through the site. How the two settle it is their own business. The sums
are in `main/stakes.py`, and the chances in `main/live_score.py`.

## Slams

A Slam is a real tournament that lasts for weeks. One at a time, run by the
Tennis captain, a founder or an admin.

1. **Sign up.** The top two of the ranking have a place waiting and confirm it.
   It can be free, or have a small entry fee.
2. **The draw.** Live on everybody's phone, ten minutes in all. It can be a
   knockout, groups or a double elimination; the site suggests one by how many
   are in.
3. **The matches.** No deadlines. Best of three at least. They are normal
   matches and count for the ranking like any other.
4. **The score again.** When somebody has counted every point of a match, its place in the
   bracket has a replay of the score, and so does the match itself: the scoreboard and nothing
   else, in front of the city of that Slam, with the umpire in the chair. It goes two or four
   times as fast, or only through the key moments: every break, set and match point, and what
   came of it.
5. **The end.** The site says who pays whom, in as few payments as possible.
   The winner takes it all, or 70/30 with the runner-up.

Whoever runs it can hand out wildcards. Someone drops out? An alternate takes
their place, or it's a walkover.

## The Race and the Finals

From January 1 to November 30 every set you win earns the Elo points it was
worth, and a lost set costs nothing. A Slam gives a bonus: 150 to the champion,
90 to the runner-up, 45 to each losing semi-finalist. Once it closes the best 4 or
8 play the Finals. The Race never touches anybody's Elo.

The page of the Finals has a postcard from everybody who plays:

- **Where they prepare:** the mountains, the city, the academy, the village, the couch or
  retirement. They say it with one tap, and it is a joke, never an address. Of whoever
  hasn't said the paparazzi have a rumour, another one every week.
- **What they bring:** the flag they play for, which is on the stamp, their last five
  matches and whoever sits in their box.
- **Their coach is on the phone,** never in the picture. What a coach says about each of
  the places is ours, not theirs, and there is a missed call for every day without a match.
- **The page asks for one thing at a time,** and a tap does it: an answer to whoever wants a
  seat in the box, the place, the flag, a coach. The rest of the players are asked too, and
  for the last one they can ask for the seat of somebody's coach themselves, once they have the
  diploma of the Academy.

In the last two weeks before the draw the Finals are on the homepage of tennis as well, and
whoever plays has them next to their name on their profile and in the teams, until they are
out. After the draw the postcards are of whoever is still in.

## Poker nights

**The poker club plays underground.** It is New York in the first years of the century,
everybody has just learned Texas Hold'em, and the old gang is back in the basement of the local
pub, O'Poures. What goes on down there is for its members and the admins: the nights, who plays
and who won, the stakes, the money, the places, the talk. The rest of the crew finds a steel
door in the cellar, with a potato in a leather jacket in front of it that says they're closed
tonight, and so does a founder who isn't in the club. They can ask to get in there, and hear
that the owner decides, but not who that is. Nothing comes out but the Elo and how a tournament
ended for each of them, once it is over, whatever the owner of the place lets the paper say, and
what the houses are called, in the ads of Poures TV.
**And nothing of it leaves the crew:** whoever isn't signed in, or is still in the lobby,
finds no page of it, no picture, no ad and no word, unless the club calls them. Then they have
an invitation, and nothing else.

**The big nights have a name of their own: PSOP**, the Poures Series of Poker. Its letters are
gold and the O is the potato of the club with the visor of a dealer. The biggest one is the Main
Event, and the year is in its name, so the next one has another name. What the four letters
stand for depends on whom you ask.

**Every big night makes the front page** of The Daily Peel, the paper on the bar: a
tournament, or a night with a name of its own. Nobody writes it. The headline, the photo and
what happened, line by line, come out of what everybody tapped at the table, about the
characters and with no money in it. The club reads it as soon as the night is over. For the
rest of the crew it is there from the moment that the captain or an admin lets it out by the
back door, with one tap, and gone with another. Then it doesn't say which day it was, nor who
asked for more chips.

**Out there everybody who plays is a superhero**. They come from another country, as if they
were Gus Hansen or Phil Hellmuth, with a stage name, a flag and the hand they like the most,
and lead a double life: a hero name, a costume and a power. They are our own, and in nobody
else's comics. All of them hang next to the door with their Elo, and each has a page,
as the tennis players do: how many times they finished first, second and third, the highest
Elo they ever had, and their days at No. 1. They are dealt at random, and whoever wants
another one picks it. Who is who is for the club to know: on the same page its members find
the player behind the mask, with their year, their career and their last nights.

Every one of them **holds a hand of seven cards**. Two are the ones they like the most, and the
five on the table are their last five tournaments: a first place is an ace, a second one a
king, a third one a queen, and so on. The place is skill, the suit is luck. A blackboard
next to the door has the table of all time, and says who holds the best hand right now.

Whoever is in the club comes down to the card room: a table under a green lamp, with the
characters of those who play the next night on the other side of it, and a clock that runs
down to that night. In the middle sits the owner, who is the captain of the club. Behind him
is his back room, with their portrait on the wall and, for whoever runs the club, everything
they can do for the others. The back door is there too, and only the captain and the admins
have the key: who gets in, and what gets out. So is the bin, where a night that somebody deleted
waits for 30 days to come back with one tap. If anybody outside asks, they import potatoes.

The nights themselves are Texas Hold'em at home: cash games, freezeouts and rebuy tournaments. Any
member can host.

- Everyone at the table follows the night on their phone and taps for
  themselves. The host can tap for anyone. Leaving is one button, and it says with
  how much: in a cash game that is 0 €, until they change it.
- So can the captain, the founders who are in the club and the admins. Until a night
  closes they can also give it to another host, link a guest to the account they made,
  and delete it, with money in it too.
- **The captain can do all that an admin can with a night,** also after it closes: link a guest,
  delete it, bring it back, and open again one that closed by itself. On a night by invitation
  only they are a guest like everybody else until they say yes, and from then on they run it
  too, next to its host.
- Friends without an account join as guests, from a link or a QR code. It opens that one
  night, and once the night is over nothing any more. Whoever sat at the table can still
  see how it ended, without the money.
- **A cash game is one table on the page too**: the pot, and around it on the same felt everybody
  who plays. Whoever looks comes first, with all that they can tap in their own place, and after
  them the others as they sit, all the way round. On a night with their own drinks a tap on their
  own glass says that there is something else in it now.
- **When somebody buys in again, tops up or leaves, the phones of the table say so**, with the
  amount, the pot and how many still play. It is for whoever still has money in the game, in a
  tournament too, and never for whoever tapped it. It rings a minute later, when that tap can't be
  taken back any more, so a slip is no news, and neither is the first buy-in of each.
- The site keeps the pot, the clock, the blinds, who is out and who gets paid.
  A night closes only when the money adds up. One that everybody forgot closes
  by itself a day after the last tap.
- **The big TV in the room is the big table.** One button on the page of the night puts it
  there. On a phone it says how: the TV opens [a short address](#poures-tv), whoever plays or
  runs the night scans what it shows, and the night is on it with one tap on the phone. A TV, a
  computer or a tablet that has the page of the night open already has "Full screen" in its
  place: one tap and it is on, and out of the full screen they are back on the page. It is the
  table from above: in the middle the clock, as big as it gets, with the blinds of a tournament
  and the time that is left, and around it everybody in their seat with their card and their
  chips. The fewer are left, the bigger they get. When somebody sits down, takes more chips or
  is out, when the blinds go up or the seats change, it is a page of a comic for a few seconds,
  and whoever wins it has the whole screen. Everybody is their character, and there is no name,
  no place and no money on it. It is there from half a day before the night until two hours
  after it.
- When a cash game has more than one table, whoever runs the night is offered **new seats** after
  an hour and a half on the same ones: one tap deals them at random, over all the tables, and "Not
  now" leaves everybody where they are for another hour and a half. Nobody moves before that tap,
  and the pot stays as it is. On a special night the tap leads to its edit page, where its seats
  are dealt. At a single table nobody is asked.
- Once it's closed, whoever lives there plays **one hand against Gus Hansen**, or the
  host when it was nobody's place: a real hand of the 2007 Aussie Millions, in the seat
  of whoever was up against him, with their cards and chips. One move, and Gus plays
  what he played then. The rest of the table watches it live and shouts what to do.
  It's all chips and no money, and the club can watch it again as a story.
- They play it with **a deck of their own**. Nobody picks its back: the site draws it from
  what they have done in the club, with the signs of their open clubs, a star for every title
  and every year they ended in the top three, a pearl for every ten tennis matches, a
  crown if they run one of those and a potato if they are a founder. No two are the same, and
  Gus holds two of its cards face down.
- Only tournaments count for the poker Elo. The money never does.
- Whoever plays online too says where, PokerStars or GGPoker, never both, and their
  name there, so that the others in the club find them.
- The club's house rules are for its members. Whoever would change one says it to the
  support, right under them.
- **A cash game doesn't stop the moment that somebody calls the end.** The big blind comes back to
  whoever had it then, and goes around the whole table once more. That is a house rule, and the
  table keeps count of it: the site has nothing to tap for it.
- Every member's own place has rules too: smoking, shoes, pets and so on, as many as they
  like. What there is to eat isn't one of them, as that is something else every time. Whoever
  lives there taps them in once and they show on every night there. There is nothing to save:
  every tap is kept as it is made, and the sign under the house says so, with an Undo. The
  captain, the founders who are in the club and the admins can do it for anybody, one place
  after the other, and change what is there, with an Undo for all of it.
- A place can have one small photo too, from Google Photos. Whoever is invited there
  finds it next to its name on the page of the night, until it's over.
- And it can have **its real address**, with the bell to ring. Whoever lives there writes it
  once, and the captain or an admin can do it for them. On the invitation and on the page of a
  night it is in an envelope with a wax seal, that breaks when you say yes: then there is the
  street, one tap to Google Maps and another one to copy it for the taxi. Say that you aren't
  coming after all, and it closes again. While they play, whoever is late still has the way
  there next to the name of the place.
- And a place says whether it has a balcony, and **a fireplace**, because everybody likes
  them. Where there is one it burns next to the name, and its light is on the felt.
- It says whether there are **kids at home**, and no more about them, so that whoever comes
  knows. From what time it has to be **quiet** is one of the rules: after 10, 11, 12 or 1, or
  never.
- All that a place says of itself is also drawn, as **a house of its own**. No two are the
  same: it is built in one of seven ways, in the colours of its owner's deck, and
  everything they tap has its spot in it. The shoes are at the door, whoever smokes is on
  the balcony, and the cat sleeps by the fire, or sits on the roof where there is none. The
  guinea pig is a black one that never stops eating: on a night there it gets a leaf of
  lettuce with every re-buy, and it is fatter and fatter until the end. The kids have the room
  with the star, and its light goes off where it has to be quiet.
- Whatever moves in **says so with a sound**: the cat meows, the glasses clink and the taxi
  honks. It is short and quiet, it comes only from a tap, and an iPhone on silent stays silent.
  A tap on what lies around the table brings it again.
- The house is in the New York of the club, before anybody played online: in Manhattan when
  the real one is in the centre of a city, in Brooklyn when it is in a neighbourhood, in New
  Jersey when it is in the suburbs. There it has **a gang of its own**, like the Bowery
  Bluffers, on the sign of its subway stop, and nobody else gets the same one. The season
  outside is the one of the day.
- On the Poker page all the members' places are on **one street**, from New Jersey to
  Brooklyn, with the subway under it. The lights are on where a night is coming, and the
  train waits at the first of them with everybody who said yes. A place that isn't set up yet
  is boarded up.
- On a night there **the house fills up**. Whoever says yes is inside with their face,
  around the table or on the roof when that is full, and whoever hasn't yet finds the
  chair that is waiting for them.
- Next to them is what the house covers: **a proper deck, chips and a poker mat**, and which
  kind: a KEM deck, like the one that the club plays with, or another, and new chips or old
  ones. If something is missing, whoever is coming can tap that they bring it, on the page of
  the night. From then on everybody sees that it's covered, and nobody is asked any more.
- **The host can say who brings what** too, as they have talked about it already: one tap on
  a face. Whoever has a good one at home is first, and the same goes for a deck that is there
  when somebody has a better one. Nobody has to confirm it.
- The goal is that everybody ends up with their own. Next to what is missing there is a quiet
  link to order it online, for whoever lives there and for the host, until somebody brings it.
- **When everybody brings their own drinks**, the page says where to buy them and until when
  that is open on the day. There are rums, whiskeys, vodkas and wines, three bottles of each
  with the prices of the shop, and two taps say which one somebody brings. Whoever brings their
  own, from anywhere, only says what it is: there is gin, tequila, tsipouro and beer for them
  too. The others see it. Nothing is ordered or paid on the site, and whoever says nothing
  brings whatever they like.
- **On that night's table everybody has a glass in front of them** with what they drink: what
  comes out of their bottle, or what they say with one tap, and water is a drink too. Whoever has
  said nothing has an empty one and is asked, before the cards and in the middle of them. A
  bottle of champagne is on the felt as well. It is the same table on the page of the night, on
  the invitation and on the TV in the room. In the list of who is at the table the glass is next
  to their face.
- They can bring **a tablet** too, if they don't mind: one tap, and there is one more for the
  clock and for Poures TV. Then they can try right away whether the clock works on it.
- **Until the cards are dealt the screens in the room are its clock**: the time as big as it
  gets, how long until the start, and "Shuffle up and deal!" when the host starts. With one more
  tap it is Poures TV. Then they all turn to the big table by themselves.
- **The host starts it whenever everybody is there.** The big button comes out an hour before
  the time that was said, and from the tap on it's ten minutes, whatever the hour: the phone of
  everybody who is coming rings, and there is a countdown on all of them and on every tablet and
  TV of the table, so that they all find their seat. Whatever else a TV had on makes room for
  it, and until the last game is over everything there is about this night, with something to
  laugh about in the breaks. The host can also say that it isn't time yet, and then the
  countdown never was.
- **Then comes a real announcer**, the one of the World Series of Poker, in his own video on
  YouTube. He is heard from the device that the button was pressed on, and every screen in the
  room writes the words as he says them. With the last one the cards are dealt: the phone of
  everybody who is coming rings with good luck and their name, and the page of the night fills
  with confetti. Whoever runs the night can see it all before, and that tells nobody. If the
  video doesn't play, or that device is asleep by then, the night starts without it.
- **It is on no TV outside its own room.** The night is by invitation only, so Poures TV doesn't
  have it, for nobody: not while it is on, not in the line along the bottom and not after. No
  phone rings to say that it has begun, but for the ones of who is coming. The screens of the room
  are for whoever is there, with the clock and then the big table.
- **One that isn't by invitation only is on Poures TV, with two final tables**, heroes against
  villains. The heroes sit on a roof over Manhattan, in their costumes. The villains are down in
  the cellar, without theirs and under the names of their other life. Who sits where comes from
  the real tables when there are two, and else every second one is a villain. Three people or
  fewer are all heroes, at one table. The chips in front of them say who has put more on the
  table, and never how much.
- Whoever is coming hears it once on the day, while the shops are still open, with what they
  said that they bring.
- **Whoever comes only for the company has the lobby**, with champagne and sushi on its table.
  Whoever runs the night sends its link, shows it as a QR code, or writes the name of somebody
  who has no phone with them. It needs no account: one tap says that they come, and another one
  which sushi to keep for them. They are on a list of their own next to the players, so they
  have no seat, no part in the money and none in the start, and their page has not a word of
  what is played next door. The street opens with the yes there too, but only from the link
  that somebody who is written down has for themselves: the one for everybody goes around.
- The five rules that matter most sit on five cards, on a felt with the two colours of the
  deck of whoever lives there: smoking, shoes, drinks, the quiet hours and until when it goes
  on. Where one of them has no answer, the next one of the form gets its card. **The rest are
  around the table**, on a smaller deck with only the drawings, and a tap says what each of
  them means. The dog, the cat and the guinea pig are around it too.
- All the places share one deck, so no two have the same card, and a table ranks them by
  their hand. The first hand is a poor one and nobody picks it: a card changes only when they
  beat Gus Hansen.

**The chips are our own**, the same on the site and, once somebody makes them, on the table:
red 25, white and blue 100, green 500, black 1000. One side is the potato of the logo, the
other one is purée. A night shows in piles what everybody starts with. In a cash game that is the
most that they can buy in for, in cents: 50 € are 8, 8, 4 and 2 of them. The free chips of
Stoixismash lie in the same piles. They have a page for everybody, with a small link at the
bottom of the site: each of them in 3D, to toss like a coin, all of them in their case and what
each stack starts with. Whoever has a place without a deck, chips or a mat finds the shop for it
there. How they are made is in [chips](chips/README.md).

The site only counts. The money is on the table, in real life.

## Records from the watches

In running and cycling there is a ranking for each distance, for the longest run and ride,
for the biggest climb and for the kilometres in all. Every member picks the one place that
their records come from, for all their clubs:

| | How they get in |
| --- | --- |
| Garmin | you add your profile once, and what is public there comes with the next pull, which an admin does by hand |
| Apple Watch | you pick the file that the Health app exports |
| Strava | you pick the file that Strava sends when you ask for a copy of your account |

- **The file stays where it is.** Your own phone or computer reads it and sends a line
  for each run, each ride and each hike: when, how far, how long, the climb, the highest
  point and the best time over each distance.
- **Newer records** need a newer file, whenever you like. It takes the place of the last
  one, so nothing counts twice.
- **Indoors, with a motor or typed in by hand** counts in the kilometres and not for a
  record.
- **You can delete all of it**, from the same place.

**Trails counts metres up.** Its rankings are for the most climbing in one outing, the highest
point, the longest trail run, the longest hike, and all the climbing together.

- **On top of its page we are a mountain range:** everybody is a mountain, as high as they have
  been, and behind them is the next one to climb.
- **What counts** is whatever the watch calls a trail run or a hike, and anything else on foot
  that goes up a mountain: 150 metres or more, at 30 per kilometre.
- **No watch keeps such records,** so they are worked out from the outings themselves. From
  Garmin that is every one of them that is public there.
- **A watch goes by the pressure of the air,** and climbs by itself when the weather changes.
  What went up faster than anybody could is left out.

**The last twelve months are a river**, on a page that Marathon, Cycling and Trails all lead to:

- **Everybody is a stream in it,** with all their sports together: the wider it is, the more
  hours on the move. It comes from a year ago and stops at today, with no goal ahead.
- **There is no ranking.** They flow next to each other in another order every day, and a
  number is always a round one: about 200 hours.
- **The kilometres are of all of us together,** and they go around the world: from
  Thessaloniki to the east, through the four cities of the Grand Slams and back home.
- **From Garmin it is every sport** of whoever shows their last 12 months there to everyone.
  From a file it is the runs, the rides and the hikes. Whoever isn't in it is under the river,
  with what is missing.

**Whoever runs or rides is an animal**, and `/athletes/` has all of them:

- **No two are the same.** Which one it is comes out of their records, and the strongest claim
  is heard first. Nobody picks one, and it changes hands once somebody goes further.
- **Their page is a guide to the animal** with their own numbers in it: where it lives, what it
  eats, how fast it goes and who its natural enemy is. Their records follow, each with its
  place among ours. Whoever plays tennis has it next to their tennis profile.
- **A marathon under three hours** has the finish line on that page, with the clock stopped at
  their time, and a tag that leads to it.
- **Whoever shows no records is an egg.** It has no numbers, and nobody knows what will come out.
- **What the bench of the Academy says** about somebody, a goal and a week, is on their page
  too, and only they see it.

## Snow

One club for skis and for snowboards, and nobody is asked which. It is snowing on its page.

- **Whoever is in it is on a chair of the lift,** with the captain first, who is called the Yeti.
- **No watch counts anything there,** so it has no records and no ranking.
- **When we go** is up to the owner of the Academy, like every other time that we go out, and the
  next one is on the page for the crew.
- **Every mountain has a page,** and the first one is the 3-5 Pigadia: how high it is, the weather
  now and for a week, what a day costs, what there is, and where to sleep. Nothing is booked or
  paid here. A place to sleep has its own page and its phone.
- **Its map is in 3D,** with the real ground and every run and lift on it. It turns with a finger,
  and a tap on a run or a lift, there or in the list, shows only that one and what there is to know
  of it. OpenStreetMap has no names for the runs, so we matched them ourselves, and the page says so.
- **The captain has the last word.** From their room they say whether it is open today, with a line,
  and change every price, what there is and the places to sleep. What they say of today is gone at
  midnight.

## The Bulldogs

Some of us are regulars at the same pub, and it's where we celebrate, hold our meetings and
take the big decisions. Which one it is they only say inside: whoever runs the club writes it
in its room, and everybody else finds a street of New York at night, with shadows behind the
glass.

The pub is on the left, and on its right is the smaller door of the same people, with burgers,
brunch and coffee. The street has the season outside: snow in the winter, with lights, a tree and
two dogs in Santa hats in December only, then blossom, an open hydrant and pumpkins.

- **One tap is all it takes.** The next seven days are glasses on a blackboard. Whoever taps
  one first calls that evening, and nobody has to say yes to it. The next ones are in, and
  another tap takes them out.
- **The others hear of it after two minutes**, so a slip is no news. Whoever is in also hears
  when the hour changes, when it's off or back on, and in the morning of the day.
- **It needs no reason.** Whoever has one writes it down. When nobody does it's somebody's
  birthday, somebody's birthday as a dog, or else that it's a Thursday.
- **The door on the right has a tap of its own.** It works like the glasses, with a burger for
  every day that gets a slice taller with each one who comes. Nobody has to say when or what: it
  is an hour before the beers of that day, or else when it was the last time. What they cook there hangs on the page as a menu, with
  where it is from and when it was like that. Whoever runs the club types it, or it comes in a
  file. The next one is on the blackboard of Poures TV too, for whoever may see it.
- **Coffee, brunch and the workspace have a tap each**, at the same door, and a day can
  have all of them. Coffee is a cup on the blackboard, with one more puff of steam for everybody
  who comes, and brunch is a pan, with one more egg. The workspace is for whoever brings a laptop. It has a button for the next day that has
  something on, and the form of another day has it too. Each starts when it did the last time.
- **There is a start and no end.** Nobody says how long they stay. All of a day stays on the page
  until it's over, in the order that it happens, and what has started goes gray little by little,
  or at once when the next thing starts. It can still be tapped.
- **Everybody has seven birthdays a year,** because that's how dogs count: their own, and every
  seventh of a year after it. Whose is coming this week is on the blackboard, and an evening for
  one of those leaves a beer mat with a bone on it. None of it says how old anybody is.
- **Whoever is in is at a window**, of the pub or of the smaller door, and the captain is at the
  door of the pub.
- **Everybody has a glass on the shelf**, as full as the last ten evenings at the pub saw them.
  Whoever looks from outside sees them all full.
- **There is a drink with one of us in its name.** It has a poster inside, and whoever runs the
  club writes on it what it's called and, once somebody tells us, what's in it. Whoever has
  their name in it has that on the shelf in the place of a beer.
- **A poster can hang at the top of the page**, on two strings. Whoever runs the club picks a
  picture on their device, and only whoever may see the evenings sees it. A tap brings it close.
- **Every evening takes you up.** There are five levels, on the stairs of the page, and each one
  is what they say to you when you walk in: from "First time here?" to the local. That one is a
  graduation: ten evenings, and at least one of them with everybody who comes these days. The
  page says how many you still need and who you haven't had a beer with, and nobody types any of
  it. On top of the stairs is the god of the Bulldogs, and the only way there is a drink with
  your name. Only the beers count for it, and nothing from next door.
- **Every evening leaves a beer mat, and so does everything next door**: when it was, why, who was there,
  and one line about what was said or decided, from anybody who was. Whoever forgot to tap has a
  week to say that they were there too, and an old one that nobody wrote down goes up at any
  time.
- **Different people have different days, and every group has its own.** Any member starts one,
  with a name, a day and an hour, and the others sign up by themselves. Nobody has to come: as
  soon as one of them taps that day it's on, and the rest of the group hears of it.
- **Everybody has an Elo for how regular they are**, one for all the evenings and one in each
  group. At every evening whoever came beats whoever didn't. Nobody loses a night from before
  they came or signed up, and nobody types any of it.
- **A last-minute one is by invitation.** Any member invites some of the others, for right now or
  for an hour of the next seven days. Only they see it, and nobody has to answer: whoever comes
  checks in when they get there, from an hour before. It has a start and no end:
  from then on it fades on the page, and six hours later it is gone. No glass, level or Elo tells
  that there was one.
- **Nobody runs a group, they vote.** Somebody suggests another name, day or hour, and the others
  have a week to say yes or no. A vote weighs as much as their Elo in that group. The majority
  changes it by itself, sooner than that if the votes that are missing can't matter any more.
- **Whoever called it and whoever runs the club** call it off, and take that back. Until it's
  over any member changes its hour and its reason.

## The Studio

The club that produces bands. It has what a record label has, except for the money: nobody pays,
and nobody gets paid.

- **Whoever runs the club signs a band** with one line, what the band is called, and sends it its
  pass on WhatsApp. That is all they have to do. With the pass the band brings the rest by itself,
  with no account, and whoever runs the club can also do any of it for them.
- **All of its records go up at once.** The band drops its MP3s, and every one finds its place by
  itself: the title, the record, the year, the order and the cover are in the file. What a file
  says wrong is fixed on the same page.
- **Or the list of them comes first.** Somebody writes the whole discography as a list, every record
  with its year and under it its songs with how long they are. It is on the page of the band as soon
  as that is open, and an MP3 that comes later finds its song by the title.
- **What isn't out yet stays a secret.** A record can wait as "not out yet": the page says only that
  something new is coming, and nobody but the band and the Studio sees a title or hears a second of
  it. One tap, and it is out.
- **Nothing is heard before the band says yes to the deal**, and only the band can say it: whole
  songs on its page, on TV and on the radio, for free. Once it takes that back its page is closed,
  and nobody hears it anywhere from that moment.
- **Every band has a page**, with an address under `/clubs/studio/`. Everything that it has
  recorded is there, the newest record first, and one tap plays it all from the start to the
  end. A song that waits for its world premiere only says so.
- **The tour is on the same page**: the nights ahead, with the tickets, and the ones that are over,
  by year. The band writes them, the old ones as well, and a night goes from the one list to the
  other by itself. The page of the club has the next nights of all of them together.
- **Whoever likes a band follows it** with one tap on its page, with an account or without one, and
  is in its stand from then on (see "The fan club").
- **What the Studio promises** is on the page of the club and on the one that the band opens with
  its pass. Poures MTV plays them. Poures Radio has whole songs of theirs in every hour. The TV
  has an ad for each with its next concert or its newest record, the radio reads that out with its
  news, and along the bottom of Poures MTV run the concerts.
- **A band that Poures MTV has already** isn't asked for anything twice: whoever signs it types the
  same name, and its songs are there. It only has to say yes to the deal, which is a wider one.
  When it leaves the Studio it stays on the channel as it was.

## Off the tour

Tennis that counts for nothing: no Elo, no ranking, no records, no Slam and no head-to-head.
It has a page of its own, `/off-tour/`, and one for each player, which the tennis profile only
links to. Everybody can see them.

1. **A match.** A player of the club plays a guest, somebody from their box or another player.
   It has all that a live match has: the score, the chair, the stands with their fans, the
   pictures, Poures TV, the replay and the phones that ring. People bet on it too, with euros
   and with chips (see "Stoixismash"). Everywhere it says OFF TOUR, and a match of the tour
   comes before it. When it ends it stays as it was counted. Its two players can delete it, but
   not once it has a finished set and somebody has a bet on it.
2. **A guest** needs no account. Everybody sees who plays, so the site keeps their first name
   and nothing else.
3. **A training** is a day, an hour and who is there: the coaches, the fitness coach and the
   partner of the player's box, other players, guests. It goes on the schedule up to two
   months before, or is written down up to a month later. With only the fitness coach it is the
   gym, and otherwise it is on court. Nobody bets on a training, and it isn't on Poures TV.
4. **Who and when is public, and nothing else is there to tell.** There is no place to write
   where it is, what they worked on, or that somebody is hurt.
5. **The player decides about theirs**, and whoever runs Tennis about all of them. One tap takes
   a training out, and one more brings it back.

## The tennis profile

Whoever plays has a page about their tennis, like the ATP's: the flag, this year next to
the whole career, the last matches, wins and losses on every surface, whoever they meet the
most, and who sits in their box. What else they do in the club is at the end of it.

- **The player says the rest**, on a page that changes only that, with one tap each: a
  tennis nationality, the hand, the backhand, the shot they are proud of, and where they
  prepare for the Finals.
- **The nationality is any flag in the world,** for any reason or for none. It has nothing
  to do with where they live. Until they pick one they play for the club, whose flag is a
  potato.
- **The flag is next to their name** in the ranking, in a head-to-head, in a live match, in
  every draw and in the teams.
- **Another player who opens it** sees how it goes between the two, and what the next set is
  worth to them.
- **The box is on it too,** and the player fills it from there.
- **The notebook** is for the player and whoever sits in the box: what the matches say,
  each with a word from the coach. Whoever leaves the box doesn't see it any more.

## Chess

We play on chess.com, mostly with days for each move, and the page of the club has the
ranking, the tables and every game.

- **Each of us is one of the gods.** Whoever leads the Elo of the club is our Magnus, and the
  others are the champion of the world that they play like: Kasparov, Karpov, Fischer,
  Kramnik, Anand, Gukesh or Sindarov, no two of us the same. Nobody picks one. It comes out of
  all the games between us, so it can change on a Monday. It takes five games to get one, and
  until then you are a pawn.
- **They have a page,** which says why that one, with the average of all of us next to each
  number, how they play, their openings, whoever they meet and their points in the tour. The
  nicest game that they've won is their Immortal, to play again move by move, with the time
  that each of the two took. The posters of all of us on the page of the club lead there, and
  so does a card on their own page.
- **Whoever is in the chess club** also sees there how it goes between the two of them, and how
  to beat them.
- **The games that are on** are there live, as on the broadcast of a tour: both of them on
  camera, the board, and a clock that runs to the deadline of whoever is to move. The page
  opens with them as they were the last time that somebody looked, and when that was more
  than five minutes ago it asks chess.com, and the new moves come in a second or two later.
  If it doesn't answer, they stay as they were.
- **Everybody plays under a flag,** any in the world. It starts as the one of their account
  on chess.com, and one tap changes it.
- **Every Monday** the new games come in by themselves, and Stockfish reads every move of
  them.

### The Poures Chess Tour

A year of points, and at the end of it a match for the title of World Champion.

1. **The points.** The tour goes from December to the end of November, and every game with
   days for each move that two of us finish in it counts: 3 for a win and 1 for a draw,
   whoever the other one is. They have nothing to do with the Elo.
2. **You have to beat the champ to be the champ.** Whoever has the title waits for the last
   match and keeps the title until somebody beats them there, whatever the points or the Elo
   say, also in a year when nobody plays for it. The first champion is whoever led the Elo
   when the first tour closed.
3. **The Candidates** are the first four of the tour, without the World Champion. Whoever
   can't play says so with one tap, and the next one comes in.
4. **The draw** is a show. The arbiter presses a button, the club hears it on the phone, and
   ten minutes later the names come out one by one, for everybody at the same moment.
5. **The matches.** Two games between Candidates, one with each color, and if it is level the
   higher place in the tour goes through. Four games for the title, and if it is level it
   stays where it was.
6. **The games are on chess.com**, with days or with minutes, as it suits the two of them. The
   first ones that they begin after the draw count, and they come in by themselves.
7. **Its page is the broadcast:** the two of them on camera, the board, the clocks, the score
   and who is watching. The members see the names, and everybody else how many they are.
8. **The arbiter** has a room for all of it: who plays, when the draw is, a result that didn't
   come in, who goes through when somebody can't play. Every tap can be taken back, and
   everybody reads what was decided.

## Teams

Any member can have a team behind them, for tennis, running, cycling or the snow. It sits in a
player's box with six seats: the coach and the assistant coach in front, then a fitness coach,
an agent, a press officer and one more, who is a hitting partner, a pacemaker, a mechanic or the
ski patrol. Cycling has a sports director for an assistant. Whoever sits there is another
member, with a second job, or somebody from outside.

1. **Nobody gets into a box without the diploma of the Academy,** whatever the seat, and
   nobody is hired from the list before they have it. It is a contract with two signatures,
   theirs and the one of whoever owns the Academy, in any order, and nobody signs in the
   owner's place. With both on it, it has a number, hangs on the wall of their page, and is
   good for every box. While the Academy is closed there is no such rule.
2. **Whoever was in a box before that stays there,** and nothing of theirs goes. Until both
   have signed, their photo has the L of a learner driver on it, wherever they are in a box.
3. **The members come first.** An empty seat shows them on top: whoever does the same for
   somebody else already, then whoever does the sport, and then the rest. One tap on a
   face sends the contract. Those without a diploma are one tap further away.
4. **The staff** is the list that everybody hires from, with the coaches first: people
   from outside, and the members who have the diploma or are in a team now. Any member puts
   somebody from outside in it: what they do, a name, a country and an email. Or they send
   them the page where people ask for the diploma themselves. Whoever still waits for theirs
   is at the end of it, for the members alone.
5. **Hiring** takes one tap there too, and an empty seat shows who of them can take it.
   Somebody new can go straight into the seat as well. In tennis it also suggests somebody,
   one at a time and with a reason: the one who always beats them knows what is wrong.
6. **The contract** has four terms and an address of its own, which the member sends,
   because the site sends no email. A chat sees only a closed folder. Another member finds
   it in the header and on their page too, and signs with one tap. Everybody else agrees
   and signs with Google, from that address or from the sign-in page with the email the
   member gave. Whoever has no diploma signs for that with the same tap, and the seat is
   theirs the moment that the Academy has signed too. One person can be in many teams,
   or in the list and in none yet. Nobody is in their own.
7. **Until they sign** whoever comes from outside talks with one member at a time, and
   the pages say how it is going. Members see the name; everybody else only the flag of
   whoever is wanted, the role and "Secret talks", and nothing of the list.
8. **A member first.** Nothing changes for a member who signs. Their page is as it was,
   with the second job under their own team.
9. **They can ask too,** in tennis. Whoever has the diploma taps an empty seat on the page of
   a player, or picks one of the players in `/teams/`, where the one who needs somebody the
   most comes first. The player says yes or no on their own page. Nobody else sees any of
   it, and when both have asked, that is a yes. After a no they can ask again in some days.
10. **From outside they only watch,** and the site opens for them on a page of their own,
    `/box/`. On it is their pass, as around the neck of whoever works at a tournament, how far
    their diploma is, the contracts that wait for them, how their players are doing and who
    of them is on court. With notifications on they hear about their own players, and about
    nobody else's. The pass is a story for Instagram too, held up in front of the court of the
    season, with their players on it. A member who is in a box has one as well.
11. **The small ads** are on the same page: the players who have an empty seat for what they
    do, whoever needs somebody the most first and with the reason. One tap asks for the seat.
    Nobody writes an ad, because an empty seat is one.
12. **Anybody can ask for the diploma,** from `/box/` too: what they do, their flag, and one
    button that signs them in with Google and is their signature. Until the Academy has
    signed as well only the members see them, and until then they can change their mind.
13. **"Looking for a player"** is a sign on whoever comes from outside and has none. It goes
    up and comes down by itself, with their contracts.
14. **Their profile** is what they do change, on the same page: username, name, photo and
    flag, what they do and since when, their athletes and their best days. The flag is next
    to their name everywhere. A member in a team has the one of their tennis nationality.
15. **The days.** Hired, gone and maybe back again: the member keeps the dates, as many
    periods as there were and as far back as they go. An admin can too. Whoever is in a box
    can also leave it by themselves.
16. **The record** is what the member did in those days: matches and Elo in
    tennis, best times in running and cycling. It changes nobody's Elo, and the snow has none.
17. **The coaches have a ranking** of their own, by the Elo that their players won with
    them.
18. **The board.** After three losses in a row it announces that the coach has its
    full support. When somebody goes, "We part as friends" stays up for a week.

`/teams/` has all of it.

## The Poures Academy

Running, cycling, tennis and snow under one roof, with a page at `/academy/` and a small link to
it at the bottom of every page.

- **It has branches of its own, and each one is a place.** An admin writes the place when
  they give it to whoever owns it, in Admin > Departments, and the signature of the owner opens
  it. The logo draws itself: a potato that has come up, with a leaf for every letter. Without
  an owner there is no Academy anywhere.
- **The owner is the general manager of the runners and the riders,** and has a badge for
  that too. They see what is missing from the profile of each one, fill it in or ask for it
  on WhatsApp, and whoever it is about hears what changed.
- **Whoever is new waits there,** with the day they came. The owner invites them to run or
  to ride, and answers whoever asks to get into Marathon or Cycling. Nobody is put in a club
  from there: they get in with a yes of their own. A new record waits there too, for a good
  word.
- **Many come for another club,** so "Somewhere else" is an answer too. After it the room
  never asks about them again, unless they ask to get in. Without an answer it stops asking
  after a month, and it doesn't ask at all about whoever is at the door of another club.
- **Somebody who isn't here yet is called on WhatsApp.** The owner says who, by name or out of
  their Google Contacts, and what for, and the message is written for them. They change it as
  they like and send it by hand. The link in it opens for one person, for a month, and whoever
  says yes there with their Google account is in. It can be taken back, and a no needs no
  reason.
- **It gets everybody out.** The owner says what it is (a run, a ride, a hike, a day in the snow
  or one at Metrisis), when and from where. The same one a week later takes one tap. The clubs it
  is for hear of it after ten minutes, and there is a message for WhatsApp too. "I'm in" is one
  tap, for anybody in the crew, and whoever is in stands at the start line as their animal, or in
  the snow as a potato on skis or on a snowboard. If it moves or it is off, only they hear of it,
  and they get a reminder the evening before.
- **It has a sauna,** for the special members of the Academy. The owner picks them, out of whoever
  runs, rides, plays tennis or goes to the snow, and says when it is hot and for how many. They
  hear of it on their phones and get in with one tap, until the benches are full. Whoever wants to
  leave does it by themselves.
- **Its page has a blackboard.** The owner writes on it, right there on the page, or puts up one
  of our ideas, and it wipes itself in two weeks. It has room for one photo of the crew too, from
  Google Photos, and only the crew sees that one.
- **It has friends.** The owner writes on its page which other clubs we are good friends with, with
  a line and a link for each, and who our external consultants are there: one of us who is in both,
  or somebody of theirs. It is a title and opens no door here. Everybody sees the clubs, and so does
  whoever is invited to Tennis, Marathon, Cycling or Snow, or called on WhatsApp. Only the crew sees
  the names of the people.
- **A friend can become a partner club.** The owner signs a partnership agreement and sends its link
  on WhatsApp. Somebody of the other club signs there with their name and no account, or says "not
  this time". With both signatures the page says that they are a partner, and since when. Without an
  answer the link closes in a month, and either of the two can end it at any time.
- **Metrisis measures athletes, and is a friend from the start.** It is at the Kaftanzoglio in
  Thessaloniki, and has a page at `/academy/metrisis/` with what they measure in each of our four
  sports and what to know before you go. A time in a race moves a treadmill there and says about how
  much air is behind it, and whoever has records here finds their own. Whoever has been measured
  puts their real number next to that, and it never leaves their device. The owner calls the crew
  there as they do for a run.
- **Something good gets a page.** The owner picks an athlete with one tap, for a record that is
  on the site anyway, and the page makes itself: them with a medal, what they did once more from
  the start, and everything that came before it. A word on its blackboard is up to the owner, who
  can also take the page back. The athlete hears of it after ten minutes, and nobody but them can
  show it to everybody. Then they have a small medal in the herd.
- **That page remembers.** Whoever does better after it races whoever they were on that day, and
  on the same day of every year they hear of what they did once more.
- **Somebody else can co-own it and have the tennis,** and until then the admins have it. Both
  have the badge of the Academy next to their other titles, whatever else they are in the
  clubs.
- **Everybody who sits in a box is from there** (Teams), and its page has all of them: whoever
  has the diploma, and whoever was in a box before there was one. The owner has them on a page of
  their own, next to the runners and the riders. They sign there for whoever asks, or say "not
  this time". They can take
  a diploma back, and it still takes nobody out of a box: only the player does that.
- **It has a team of its own.** The owner hires anybody for it: a member, somebody of the staff,
  in a box or not, or somebody new. They get a contract with the owner's signature on it already,
  and theirs is for the diploma too, if they have none. No box changes with it, and either of the
  two can end it. Without the diploma nobody is on that team.
- **`/academy/team/` says who is who:** whoever owns it, whoever has one of its sports, its own team
  (the coaches, whoever trains with the athletes and the office), and the rest of the staff.
- **`/academy/press/` is for whoever writes about it.** The news are what has been signed, and what
  the blackboard says. Next to them are the numbers, the logo to take, and whom to ask: the
  press officer of its own team, and until there is one the owner.
- **Its welcome takes a minute** and plays by itself, at `/academy/welcome/`: the four sports, the
  tennis tour, the clubs that it is friends with, who waits for whoever is new, and where we stand
  that day. Four people at most have their name in it: whoever runs the Academy, the coaches, and
  then its own team. The same goes for the clubs, and whoever links us with them is only a number.
  There is nothing to press but a pause. A button on the page of the Academy opens it, another one
  next to its friends, and one under every call.
- **The coach of the players** is whoever has the first seat in the box of the one who runs
  the tennis (Teams). Nobody picks them again. In the same way the instructor of the snow is
  whoever has the first seat in the Snow box of the owner, and is on the page of Snow too.
- **Every summer it has camps,** and the main one, the Poures Summer Camp, is in Málaga. That is why
  we are friends with Spain. The camp has a page of its own, `/academy/malaga/`: a day there, hour
  by hour, the clay, the beaches, summer and off season in numbers, and how to order a coffee. The
  days of the next one go on the blackboard.
- **The page** has the four of them and the staff by name, and the rules of the house.
  Everybody else is a number there, or an animal: how many they are, how far they have been, and
  the best that they have done.

## The guide

One page says how all of this works, with a drawing for each thing: the clubs as one house, who
is who, how a match becomes Elo, what a Slam goes through. It is at `/guide/`, in the menu and at
the foot of every page, and in the header for whoever may need it.

- **Everybody has it,** with an account or without one, and each reads what is for them. The
  drawing of who is who shows them where they stand.
- **The drawings are made in Excalidraw,** in the colours of Open Color, and draw themselves the
  first time that somebody gets to them. Phones have their own, with the same words bigger.
- **Whoever wants one takes it home:** a link under it opens it in Excalidraw, in their language.
  And all of it prints, two drawings to a sheet.
- **A room of the house opens its chapter** with a tap, and under each chapter are the pages that
  it is about.

## The rest

- **An app on your phone**: the site installs from the browser, no store. On an iPhone
  poures.club/app shows the buttons to tap, one by one and in the language of the phone.
- **Phone notifications**, for whoever turns them on. The site sends no email. An iPhone
  has them only in the app, so the app asks the first time that it opens.
- **Five languages**: Greek, English, Spanish, Danish and Russian.
- **Year in review**, for the club and for each player, from Christmas Day.
- **Birthdays**, day and month, for the members.
- **Panta Rhei**, your own life counted in seconds, weeks and club numbers.
- **A tour** of the clubs, and pictures to share of matches, draws and players.
- **Instagram**, one question on the homepage for the whole site. With a yes the name of a
  member is on their page, and in the box of every story that they are in, ready for a tag.
  With a no they see no buttons for stories either. It changes in their profile.
- **Christmas on the poker pages**: trees and lights in December. A look only.
