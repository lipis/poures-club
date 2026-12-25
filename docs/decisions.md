# What we decided, and why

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
- **Undo instead of "are you sure?"** Only what is gone for good asks first.
- **Strict about results and money, easy about the rest.** The pot, the places
  and the scores must be right. The clock and the seats are up to the table.
- **Small and quiet decoration.** Seasons and holidays are a touch, not a
  costume. Everything Christmas ends on January 7.

## Privacy

- Emails are for sign-in and the profile picture. Only the admins see them.
- Phone numbers show only to the people who need them: tennis players, founders
  and admins, and a captain for their own club.
- Members see the day and month of a birthday. The year is for you and the
  admins, unless you open your Panta Rhei page.
- Poker amounts stay in the poker club.
- Garmin records count only if they are public there. No public, no data.
- Private pages answer "not found", so nobody can even tell they exist.
- A message to members isn't kept anywhere.
- No member data in the repository: code, tests, issues, pictures, anything.

## The rankings

- Every club has its own Elo and they never mix. All start at 1500 with K 32.
- Nothing but a match changes the tennis Elo: no bonuses, no decay.
- Nobody disappears from the past. A member who leaves keeps their results; a
  deleted one shows as "Former member".

## The look

- Greek and English, nothing else. Greek is the original.
- One palette (Open Color), one icon set (Bootstrap Icons), no circles.
- The logo is a potato. It belongs to all the clubs, so it carries nothing of
  any one of them.

## The tech

- Python, Flask and Google's datastore: boring, cheap and they work.
- Pages from the server, swapped in place with htmx. No big front-end framework.
- Every merge goes live by itself, with no manual step.

## What we took out

Please don't bring these back:

| Gone | Because |
| --- | --- |
| All email, and the feedback form | nobody reads email; phone notifications do the job |
| Passwords and the other sign-ins | Google is enough |
| Settings pages and announcements | constants in the code are simpler |
| The list of courts | nobody needed it |
| Russian, Spanish and Japanese | two languages are plenty |
| jQuery, Bootstrap, Less, Font Awesome | our own small base does it |
