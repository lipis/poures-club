# How we like it, and why

The short list. If you want to change something here, talk about it first.

## The idea

- **For fun, for friends.** A feature is worth it if it gets people playing
  more often or makes a better story afterwards.
- **Tennis first.** The other clubs never push it off the front page. A member
  who doesn't play tennis lands on their own clubs instead.
- **As few options as possible.** The site works out what it can (the date, who,
  the usual values) and asks only the rest. No settings pages; a number that
  rarely changes is a constant in the code.
- **As few taps as possible, phones first.** Most people are on a phone, next to
  a court or a table.
- **Photos come from Google Photos, or not at all.** Nobody uploads files. The
  one exception is a profile picture taken with the phone there and then.
- **Undo instead of "are you sure?"** Only what is gone for good asks first.
- **Strict about results and money, easy about the rest.** The pot, the places
  and the scores must be right. The clock and the seats are up to the table.
- **A bet is always for the same thing:** a dinner for two, up to 100 €. Enough to
  care, and nobody has to agree on more. Only the food and the sets change.
- **Small and quiet decoration.** Seasons and holidays are a touch, not a
  costume. Everything Christmas ends on January 7.
- **Two admins at least, never more than three.** The club goes on whoever is in
  charge. The same for the Google project that keeps the data.
- **Captains run their club, founders back them up.** A founder can do all of it
  too, and the site says so whenever they act in somebody else's club.

## Privacy

- Emails are for sign-in and the profile picture. Only the admins see them.
- Phone numbers show only to the people who need them: tennis players, founders
  and admins, and a captain for their own club.
- Members see the day and month of a birthday. The year, and the hour if you
  gave it, are for you and the admins, unless you open your Panta Rhei page.
- Poker amounts stay in the poker club.
- Garmin records count only if they are public there. No public, no data.
- Private pages answer "not found", so nobody can even tell they exist.
- A page made for one member has an address nobody can guess and starts closed.
  Only they open it to whoever has the link, and they can close it again.
- An invitation-only poker night is its host's alone: until it ends only the
  host and the people on the list know of it, not even the captain or the
  admins. Its link, its QR code, its notifications and its box in the header
  don't say what it is for: that shows to the people on the list, once they are
  signed in. Then it is on the club's page and counts like any other.
- An invitation takes a yes or a no and never asks why. After a no only the
  host can ask again, and whoever is invited sees who is coming only after a yes.
- Whoever said yes is at the table, so the host's list keeps only those who
  haven't answered and those who said no. The host and the admins hear every
  answer on their phones. For an admin who isn't on the list that is all: who
  said yes or no, and still nothing of the night.
- A special night (the New Year's one) starts as a demo of itself: the host
  clicks through everything, and nobody finds it or hears a thing until the host
  makes it real. After that every change waits ten quiet minutes before it
  leaves for the phones, and one taken back in the meantime never does. It
  doesn't start by itself: the host checks everything and presses the button.
- A message to members isn't kept anywhere.
- No member data in the repository: code, tests, issues, pictures, anything.

## The rankings

- Every club has its own Elo and they never mix. All start at 1500 with K 32.
- Nothing but a match changes the tennis Elo: no bonuses, no decay.
- Nobody disappears from the past. A member who leaves keeps their results; a
  deleted one shows as "Former member".

## The look

- Greek, English, Spanish and Danish, everything in all four. Greek is the
  original. Admin pages are only in English.
- One palette (Open Color), one icon set (Bootstrap Icons), no circles.
- The logo is a potato. It belongs to all the clubs, so it carries nothing of
  any one of them.

## The tech

- Python, Flask and Google's datastore: boring, cheap and they work.
- Pages from the server, swapped in place with htmx. No big front-end framework.
- Google is the only sign-in, and phone notifications are the only messages. No
  passwords, no email.
- The CSS base and the scripts are our own and small. No jQuery, no Bootstrap.
- Every merge goes live by itself, with no manual step.
