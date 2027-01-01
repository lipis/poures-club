"""/box/: where whoever is in somebody's box from outside lands (teams.py), and the way in for
whoever would like to be in one (Lipis, 2026-12-31: "can we have a special edit profile
landing page for them?", "to add your self on the roast?", "and they can see if people
looking to hire", "some times maybe a coach would like to work with someone").

1. It is their homepage: after Google, from the logo, from the app on their phone, and from
   whatever is only for the members. The ranking and the rest are next to it in the menu.
2. On top is their pass, as around the neck of whoever works at a tournament, and next to it
   the form with all that somebody from outside can change. The pass follows what they type
   (site/box-pass.ts). The form is open until they have saved it once, and from then on it
   opens with a tap.
3. Whatever waits comes before that: the contracts to sign, and the seats that they have asked
   for. After it come their players, with who of them plays right now, or in the Finals in some
   days (bit/finals_card.html).
4. "Looking for a player" hangs from the pass and is on their page, for as long as they have
   none (teams.Person.looks). They never turn it on or off.
5. Then come the ads: the players with an empty seat for what they do, whoever needs somebody
   the most first and with the reason (scout.py). One tap asks for the seat, and the player
   says yes or no. Nobody writes an ad, because an empty seat is one.
6. Somebody who isn't in the list asks to be there from the same address: what they do, their
   flag and one button, which is their signature for the Academy (diplomas.py). Whoever has no
   account goes to Google with it, and only then gets one (auth.join_staff). Whoever is in the
   lobby leaves it with that. The ads are under it, one for every kind of seat, so that they see
   what it is about.
7. How far their diploma is comes before everything else. Without it the ads are there to read,
   and nobody can ask for a seat.
8. Until they have it, or without an Academy until somebody hires them, they can go back: off
   the list, and into the lobby.
9. A member finds the ads there too, as they can have a second job, and a button that sends the
   page to somebody they know. An admin opens the one of anybody from outside from Admin >
   Members, to write it for them.
10. The pass is a story for their Instagram too (box_story.py), once they have saved the form. A
   member has one for as long as they are in a box."""

import collections
from datetime import datetime
import functools
import zlib

import flask
import flask_wtf
import wtforms

import auth
import avatars
import box_story
import clubs
import diplomas
import flags
import greek
import i18n
from i18n import gettext as _
import model
import og_cards
import seasons
import slam_store
from slam_store import local_date
import teams
import util

from main import app
from .google_photos import picking
from .instagram import valid_name
from .my_runs import story_lang
from .og import brand
from .og import drawn
from .og import face
from .og import jpg
from .team import HOME
from .team import can_ask
from .team import can_join
from .team import choices
from .team import how_it_goes
from .team import ideas_of
from .team import is_for_all
from .team import is_me
from .team import of_them
from .team import tapped_or_400
from .team import to_google
from .team import to_take
from .team import typed_work
from .team import waiting_for

# In flask.session: [their flag, the seats that they had asked for], for whoever has only just
# taken themselves off the list.
OFF = 'box-off'

# What it is about, with an Academy that has to sign and without one.
SIGNS_IN = (
  'Πες τι κάνεις και υπόγραψε για το δίπλωμα της Academy. Με αυτό σε προσλαμβάνουν οι παίχτες μας.'
)
COMES_IN = 'Πες τι κάνεις και μπες στη λίστα. Από εκεί προσλαμβάνουν οι παίχτες μας.'

MOST_WORDS = 500  # in their best moments, in letters
ADS = 6  # as many as there are seats in a box
STORY = 1  # goes up when the story of a pass changes, so that nobody gets the one from before

# A player with an empty seat. why: a scout.Idea, for whoever can ask for it. pay: the small
# print, another one every day.
Ad = collections.namedtuple('Ad', 'player role why pay')


class OutsiderForm(flask_wtf.FlaskForm):
  whose = None  # the key of whoever it is about

  nickname = wtforms.StringField(
    'Username',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=teams.LONGEST)],
    filters=[util.strip_filter],
  )
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField('Εθνικότητα', choices=flags.choices())
  instagram = wtforms.StringField(
    model.User.instagram._verbose_name,
    [wtforms.validators.Optional(), valid_name],
    filters=[util.strip_filter],
    description='Αν το βάλεις, το βλέπουν όλοι στη σελίδα σου.',
  )
  since = wtforms.IntegerField('Στη δουλειά από', [wtforms.validators.Optional()])
  moments = wtforms.TextAreaField(
    'Αθλητές και μεγάλες στιγμές',
    [wtforms.validators.Length(max=MOST_WORDS)],
    description='Ένα σε κάθε γραμμή. Κανείς δεν το ελέγχει.',
  )

  def validate_nickname(self, field):
    problem = model.User.name_problem(field.data, self.whose)
    if problem:
      raise wtforms.ValidationError(problem)

  def validate_since(self, field):
    if not teams.FIRST_YEAR <= field.data <= local_date(datetime.utcnow()).year:
      raise wtforms.ValidationError('Έλεγξε τη χρονιά.')


###############################################################################
# The ads
###############################################################################
def seats_taken(jobs):
  """{the key of a player: the seats of their box that aren't empty}, in tennis."""
  taken = collections.defaultdict(set)
  for job in jobs:
    if job.sport == clubs.TENNIS and not job.is_over:
      taken[job.user.key].add(job.role.key)
  return taken


def pay_of(user_db):
  return teams.of_today(teams.WANTED, user_db.username)


def ads_for(worker_db, jobs):
  """([Ad] for somebody who can sit in a box, with the seat for what they do, the rest of the
  players that they can ask for). jobs: everybody's."""
  does = teams.person_of(worker_db, of_them(worker_db, jobs), diplomas.of(worker_db)).role.key
  taken, ideas = seats_taken(jobs), to_take(jobs)
  ads = []
  for idea in ideas:
    theirs = [job for job in jobs if job.user.key == idea.who.key]
    role = teams.seat_for(theirs, clubs.TENNIS, does)
    if role not in taken[idea.who.key] and len(ads) < ADS:
      ads.append(Ad(idea.who, teams.ROLE[role], idea, pay_of(idea.who)))
  shown = {ad.player.key for ad in ads}
  return ads, [idea.who for idea in ideas if idea.who.key not in shown]


def ads_for_all(jobs):
  """([Ad] for whoever isn't in the list, a different kind of seat on each for as long as there
  is one, how many seats are empty). jobs: everybody's."""
  taken, seats = seats_taken(jobs), teams.SEATS[clubs.TENNIS]
  player_dbs = [db for db in model.User.players() if db.active]
  empty = {db.key: [key for key in seats if key not in taken[db.key]] for db in player_dbs}
  in_tennis = [job for job in jobs if job.sport == clubs.TENNIS and not job.is_over]
  who = [idea.who for idea in ideas_of(player_dbs, in_tennis) if empty[idea.who.key]]
  ads, shown = [], collections.Counter()
  for db in who[:ADS]:
    role = min(empty[db.key], key=shown.__getitem__)
    shown[role] += 1
    ads.append(Ad(db, teams.ROLE[role], None, pay_of(db)))
  return ads, sum(map(len, empty.values()))


###############################################################################
# The page
###############################################################################
@app.route('/box/', methods=['GET', 'POST'])
def box_home():
  """Their homepage for whoever comes from outside. For everybody else, how to get there."""
  outsider_db = auth.current_outsider_db()
  if outsider_db:
    return desk(outsider_db)
  if flask.request.method == 'POST':
    return flask.redirect(teams.BOX)  # they have signed out in another tab
  user_db = auth.current_user_db()
  jobs = teams.everyone()
  if not can_join():
    person = teams.person_of(user_db, of_them(user_db, jobs), diplomas.of(user_db))
    return page(
      'member',
      user_db,
      person=person,
      flag=teams.flag_of(user_db),
      sport=person.sport,
      role=person.role,
      story=story_of(user_db, person),
      **ads_of(can_ask(), jobs),
    )
  ads, empty = ads_for_all(jobs)
  here = flask.request.headers.get('X-Appengine-Country')
  return page(
    'join',
    user_db,
    ads=ads,
    empty=empty,
    signer=None if user_db else whoever_signs(),
    flag=flags.guess(here, HOME),
    sport=clubs.TENNIS,
    role=teams.ROLES[0],
  )


box_home.takes_outsiders = True  # see auth.outsiders_only_watch()


def ads_of(me, jobs):
  """What the page has about them. me: whoever can ask for a seat, None for whoever only reads."""
  if me:
    ads, others = ads_for(me, jobs)
    return {'ads': ads, 'others': others, 'can_ask': True}
  ads, empty = ads_for_all(jobs)
  return {'ads': ads, 'empty': empty}


def whoever_signs():
  """Whoever comes from the sign-in and has no account here yet (auth.SIGNER), with the name and
  the photo that Google has of them for their pass, or None. Nothing of it is saved."""
  signer = flask.session.get(auth.SIGNER)
  if not signer:
    return None
  return model.User(name=signer['name'], email=signer['email'], google_photo=signer['picture'])


@app.route('/box/<int:user_id>/', methods=['GET', 'POST'])
@auth.admin_required
def box_desk(user_id):
  """The one of somebody else, for an admin to write."""
  outsider_db = model.User.get_by_id(user_id)
  if not outsider_db or not outsider_db.outsider:
    flask.abort(404)
  return desk(outsider_db)


def desk(outsider_db):
  """The page of somebody in the list, and what they save on it."""
  mine, jobs = is_me(outsider_db), teams.everyone()
  theirs = of_them(outsider_db, jobs)
  person = teams.person_of(outsider_db, theirs, diplomas.of(outsider_db))
  career = outsider_db.career or model.Career()
  form = OutsiderForm(obj=outsider_db, since=career.since, moments=career.moments)
  form.whose = outsider_db.key
  sport, role = typed_work() if form.is_submitted() else (person.sport, person.role.key)
  if form.validate_on_submit():
    save(outsider_db, form, sport, role)
    if not mine:
      return flask.redirect(flask.url_for('user_list', view='teams'))
    flask.flash(_('Αποθηκεύτηκε.'), category='success')
    return flask.redirect(teams.BOX)
  return page(
    'home',
    outsider_db,
    is_me=mine,
    form=form,
    # Nobody has saved it yet, something in it is wrong, or they are in Google Photos right now.
    is_open=career.moments is None
    or form.is_submitted()
    or not mine
    or bool(picking('photo/%d' % outsider_db.key.id())),
    flag=outsider_db.country,
    sport=sport,
    role=teams.role_of(role),
    most_words=MOST_WORDS,
    person=person,
    offers=waiting_for(outsider_db) if mine else [],
    applications=teams.applications(outsider_db, datetime.utcnow()) if mine else [],
    story=story_of(outsider_db, person) if mine else None,
    **how_it_goes(theirs),
    **(ads_of(can_ask(), jobs) if mine else {}),
  )


def save(outsider_db, form, sport, role):
  lines = [line.strip() for line in (form.moments.data or '').splitlines()]
  outsider_db.rename(form.nickname.data)
  outsider_db.populate(
    name=form.name.data,
    country=form.country.data,
    instagram=form.instagram.data,
    career=model.Career(
      sport=sport,
      role=role,
      since=form.since.data,
      moments='\n'.join(filter(None, lines)),
      walk_on=outsider_db.is_walk_on,
    ),
  )
  outsider_db.put()
  if diplomas.lacks(outsider_db):  # a diploma says what it was signed for
    diplomas.set_work(outsider_db, sport, role)


def page(scene, user_db, **more):
  """scene: 'home' for whoever is in the list, 'join' for whoever could be, and 'member' for the
  members. user_db: whose pass it is, None for a visitor."""
  line = _(way_in())
  return flask.render_template(
    'teams/box.html',
    html_class='box-page',
    title=_('Στο box'),
    share_title=_('Ψάχνεις παίχτη;'),
    description=line,
    way_in=line,
    og_image=flask.url_for('og_box'),
    scene=scene,
    user_db=user_db,
    link=util.site_root() + teams.BOX,
    **{'is_me': False, 'can_ask': False, **more, **choices()},
  )


@app.template_global('box_way_in')
def way_in():
  return SIGNS_IN if diplomas.needed() else COMES_IN


###############################################################################
# Into the list, and off it again
###############################################################################
@app.route('/box/join/', methods=['POST'])
def box_join():
  """They put themselves in the list, or back in it. Somebody with no account here goes to
  Google first, and comes back as one of the staff (auth.outsider_sign_in)."""
  tapped_or_400()
  user_db, signer = auth.current_user_db(), flask.session.get(auth.SIGNER)
  if not can_join():
    return flask.redirect(teams.BOX)
  flag, asked = flask.session.pop(OFF, None) or (None, [])
  if not flask.request.form.get('sport'):  # the undo of leaving it
    if user_db and flag:
      join(None, user_db.career.sport, user_db.career.role, flag, user_db)
      teams.walk_back(asked, datetime.utcnow())
    return flask.redirect(teams.BOX)
  sport, role = typed_work()
  flag = flags.clean(flask.request.form.get('flag')) or HOME
  if not user_db and not signer:
    flask.session[auth.JOINS] = [sport, role, flag, i18n.get_lang()]
    return to_google(teams.BOX)
  join(None if user_db else signer, sport, role, flag, user_db)
  text = _('Υπέγραψες. Τώρα υπογράφει η Academy.') if diplomas.needed() else _('Είσαι στη λίστα.')
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('box_leave'))
  return flask.redirect(teams.BOX)


box_join.takes_outsiders = True  # a page of theirs from before: they are in the list already


def join(signer, sport, role, flag, user_db):
  auth.join_staff(signer, sport, role, flag, i18n.get_lang(), user_db=user_db)


@app.route('/box/leave/', methods=['POST'])
@auth.account_required
def box_leave():
  """Off the list, for whoever isn't in it for everybody yet (User.is_walk_on)."""
  tapped_or_400()
  outsider_db = auth.current_outsider_db()
  text = _('Το συμβόλαιο σκίστηκε.') if diplomas.needed() else _('Βγήκες από τη λίστα.')
  if outsider_db and outsider_db.is_walk_on:
    flag = outsider_db.country
    asked = teams.walk_off(outsider_db, datetime.utcnow())
    auth.go_to_lobby(outsider_db)
    flask.session[OFF] = [flag, asked]
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('box_join'))
  return flask.redirect(teams.BOX)


###############################################################################
# Their pass as a story
###############################################################################
def on_story(user_db, person):
  """What is on it but for the faces, as box_story.held_up() has it."""
  names, role = ', '.join(db.nickname for db in person.players), person.role
  if names:
    below = _('Στην ομάδα: {name}', name=names), '%s: %s' % (_('Καθήκοντα'), _(role.duty))
  else:
    below = _('Ψάχνει παίχτη'), _(teams.of_today(teams.WANTED, user_db.username))
  return {
    'job': {
      'icon': role.icon,
      'role': _(role.name),
      'sport': _(person.sport_name),
      'key': person.sport,
      'zones': [_('Κερκίδα'), _('Καντίνα'), _('Γήπεδο')],
      'plays': not user_db.outsider,
    },
    'court': seasons.slam_look(slam_store.today()),
    'year': slam_store.today().year,
    'below': below,
    'brand': brand(),
    'address': util.site_root().split('://')[-1],
  }


def story_of(user_db, person):
  """What its button and its box need (macro/story.html), or None for whoever has none: a member
  who is in no box, and somebody from outside before they have saved what is on their pass."""
  career = user_db.career or model.Career()
  has_one = career.moments is not None if user_db.outsider else bool(person.players)
  if not has_one:
    return None
  faces = [avatars.version(db) for db in (user_db, *person.players)]
  told = repr((STORY, user_db.name, teams.flag_of(user_db), faces, on_story(user_db, person)))
  url = functools.partial(
    flask.url_for, 'box_story_picture', lang=i18n.get_lang(), v='%08x' % zlib.crc32(told.encode())
  )
  page = teams.BOX  # nobody else opens theirs yet
  if not user_db.outsider or is_for_all(user_db):
    page = flask.url_for('player_profile', username=user_db.username)
  return {
    'url': url(),
    'download': url(download=1),
    'file': 'box-%s.jpg' % util.slugify(greek.latin(user_db.nickname)),
    'title': '%s · %s' % (user_db.name, _(person.role.name)),
    'page': util.site_root() + page,
  }


@app.route('/box/story.jpg')
@auth.account_required
def box_story_picture():
  """Of whoever is signed in. lang: the language that it is in, download: as a file to keep."""
  story_lang()
  user_db = auth.account_db()
  person = teams.person_of(user_db, of_them(user_db, teams.everyone()), diplomas.of(user_db))
  story = story_of(user_db, person)
  if not story:
    flask.abort(404)
  photos = avatars.many([user_db, *person.players])
  data = drawn(
    box_story.held_up,
    {'name': user_db.name, 'photo': face(photos, user_db), 'flag': teams.flag_of(user_db)},
    players=[(face(photos, db), db.nickname) for db in person.players],
    **on_story(user_db, person),
  )
  response = jpg(data, 86400, private=True)
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % story['file']
  return response


###############################################################################
# What a chat shows of it
###############################################################################
@app.route('/og/box.jpg')
def og_box():
  who = 'Το όνομά σου', teams.ROLES[0].name
  card = drawn(og_cards.pass_card, 'Ψάχνεις παίχτη;', 'Στο box', way_in(), *who, brand())
  return jpg(card, 3600)
