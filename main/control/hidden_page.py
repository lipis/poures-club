"""Admin > Hidden pages: the pages that nothing on the site leads to, and those that
only a few of us know of. All of them are on the Admin home too, one tap away (Lipis,
2026-12-27).

Whoever is looking finds here only what they may open, and nothing says that there is
more: a private page of a member is a secret for the other admins too.

A new personal page comes in by itself (secret_pages.PAGES), but wants a name in ABOUT, and
those of the athletes (athlete_pages.py) have one for all of them. One whose member isn't in the
code has a form there, where the one who made it can say whose it is. Any other hidden page needs
its line here. Each has a picture of its own, the one that its link has too (og_image): behind
the same door as the page, unless it says nothing. Tests look for those without a link and for
those without a picture."""

import collections

import flask
from google.appengine.ext import ndb

import academy_store
import annex
import athlete_pages
import auth
import bet
import bets
import branches
import clubs
import contracts
import eggs
import legends
import model
import my_runs
import my_year
from once import asking_once
import poker_store
import secret_pages
import slam_store
import util

from main import app
from . import page_files
from . import tv_photos
from .academy import BENCH
from .academy import COURTS
from .academy import picture_url
from .athlete_page import share_image as athlete_share
from .music import door as backstage_door
from .band import band_share
from .band import saved as band_file
from .champ import champ_share
from .club import captain_of
from .dj import dj_share
from .family import at_home
from .family import family_person
from .family_homes import list_keeper
from .family_stage import on_stage
from .foodie import foodie_share
from .history import viewer
from .my_year import players_of
from .og import og_page_url
from .pact import way as way_to_pact
from .poker import admin_name
from .poker import night_picture
from .poker import night_url
from .radio import radio_share
from .secret_page import LONGEST
from .secret_page import TapForm
from .secret_page import endpoint_of
from .secret_page import is_open
from .secret_page import link_to
from .secret_page import may_open
from .stream import is_in as has_streams
from .summit import all_summits
from .summit_vote import can_see
from .tour import RIVAL_PAGES

# icon: of Bootstrap Icons, or in its place the address of a small picture: somebody's
# face, a club. image: the address of its share image. about: who it is about. who: who
# gets in, when the address isn't enough. ways: what leads there. key: of a personal page
# with a switch, whose address can change too. public: whether that one is. link: what Share
# sends, None for the address of the page and '' for no Share: there is nobody to send it
# to, or it has invitations of its own.
Page = collections.namedtuple(
  'Page',
  'name url icon image about who ways key public link',
  defaults=('', '', '', '', (), '', False, None),
)

# The personal pages by their key: the name, the icon when it is about nobody with an
# account, and what leads there apart from their own profile.
ABOUT = {
  eggs.RUNS: ('42.195', '', 'their face at the sub-3 on the Marathon page'),
  'road': ('Runs and rides', '', ''),
  'duo': ('Two big days', '', ''),
  'rafters': ('The marathons', '', ''),
  'band': ('The band', 'music-note-beamed', ''),
  'champ': ('The champion', '', 'a thumb up on the page of one match'),
  'foodie': ('The foodie', '', ''),
  'dj': ('The DJ', 'vinyl', ''),
  'radio': ('The radio', 'broadcast', ''),
  annex.KEY: ('The door', 'door-closed', ''),
  tv_photos.KEY: ('Photos on Poures TV', 'camera', ''),
  # The page of a club, which is here only for what comes in a file.
  clubs.BULLDOGS: ('the Bulldogs', '', ''),
}
ATHLETE = 'What they did', '', ''
# Some have names in their file, which the code doesn't know: {key: what gives the file}.
# There `band` is the name of the page, and `name` whoever it is about.
NAMED = {'band': band_file}
# Their share images: the site draws them, or they came in the file of the page.
DRAWN = {eggs.RUNS: 'og_my_runs', 'road': 'og_road', 'duo': 'og_duo', 'rafters': 'og_rafters'}
FILES = {
  'band': band_share,
  'champ': champ_share,
  'foodie': foodie_share,
  'dj': dj_share,
  'radio': radio_share,
}


def words_about(key):
  """(name, icon, what leads there), as in ABOUT."""
  return ATHLETE if secret_pages.is_given(key) else ABOUT.get(key, (key.capitalize(), '', ''))


def share_image(key):
  if key in DRAWN:
    return flask.url_for(DRAWN[key])
  if secret_pages.is_given(key):
    return athlete_share(key)
  return FILES[key]() if key in FILES else ''


def personal(me):
  """The pages about one of us, the inside of the bus and The Bet."""
  whose = {eggs.RUNS: my_runs.OWNER, **secret_pages.members()}
  found = map(model.User.known, {name for name in whose.values() if name})
  people = {db.known_as: db for db in found if db and db.active}
  pages = []
  for key, theirs in whose.items():
    endpoint, user_db = endpoint_of(key), people.get(theirs)
    if (theirs and not user_db) or not may_open(endpoint, me):
      continue
    if athlete_pages.is_surprise(key, me):
      continue
    name, icon, way = words_about(key)
    title, person = names_of(key)
    has_switch = secret_pages.is_page(key)
    public = has_switch and is_open(key)
    ways = [way] if way else []
    if user_db:
      way_in = 'three taps on the photo of %s' if public or not has_switch else 'the profile of %s'
      ways.insert(0, way_in % user_db.nickname)
    who = who_sees(key, public, user_db, people.get(my_runs.OWNER), me) if has_switch else ''
    pages.append(
      Page(
        title or name,
        flask.url_for(endpoint),
        user_db.avatar_url_size(64) if user_db else icon,
        share_image(key),
        about=user_db.nickname if user_db else person,
        who=who,
        ways=ways,
        key=key if has_switch else '',
        public=public,
        link=link_to(endpoint, me) if has_switch else None,
      )
    )
  # The bus is empty before the band has its file, and only whoever adds that knows.
  sees_band = may_open('band_page', me)
  if may_open('band_bus', me) and (sees_band or band_file()):
    who = '' if is_open('band') else 'Only the admins and whoever they send it to'
    ways = ['the bus on the page of the band'] if sees_band else []
    url, image, link = flask.url_for('band_bus'), flask.url_for('og_bus'), link_to('band_bus', me)
    pages.append(Page('Inside the bus', url, 'bus-front', image, who=who, ways=ways, link=link))
  if backstage_door():
    runs = (people.get(name) for name in (secret_pages.member_of('band'), my_runs.OWNER))
    who = 'Only %s' % ' and '.join(
      [*(db.nickname for db in runs if db and db.key != me.key), 'you']
    )
    url, image, ways = flask.url_for('backstage'), flask.url_for('og_tv'), ['Poures TV']
    pages.append(Page('Backstage', url, 'sliders', image, who=who, ways=ways, link=''))
  if bets.first():
    url, image = flask.url_for('bet_page'), flask.url_for('og_bet')
    pages.append(Page('The Bet', url, 'fork-knife', image, ways=['the list of the bets']))
  return pages


def names_of(key):
  """(the name of the page, the name of whoever it is about) as its file has them."""
  file = NAMED[key]() if key in NAMED else None
  return (file['band'], file['name']) if file else ('', '')


def who_sees(key, public, user_db, maker_db, me):
  """Who sees a page with a switch, and whose the switch is. user_db: who it is about."""
  if public:
    if not user_db:
      return 'Public, for whoever has the address'
    return 'Public, on the profile of %s, Poures TV and search engines' % user_db.nickname
  if secret_pages.is_given(key):
    others = ['the Academy', 'the admins']
    others = [user_db.nickname, *others] if user_db.key != me.key else [*others, 'you']
  else:
    others = [db.nickname for db in (user_db, maker_db) if db and db.key != me.key]
    others.append('you')
  who = 'Only %s and whoever was sent a link' % ', '.join(others)
  switch = 'you make'
  if user_db and user_db.key != me.key:
    both = secret_pages.has_switch(key, me)
    switch = 'one of you makes' if both else '%s makes' % user_db.nickname
  return '%s, until %s it public' % (who, switch)


def picks(me):
  """{key: (everybody it may be about, who that is, whether somebody has said so)} of the
  pages whose member `me` picks. Until then the one most like the name in the file."""
  found = {}
  for key in secret_pages.PAGES:
    if secret_pages.picks_member(key, me):
      user_dbs = sorted(model.User.members(), key=lambda db: db.nickname.lower())
      picked = next((db for db in user_dbs if secret_pages.is_about(key, db)), None)
      likely = picked or secret_pages.namesake(names_of(key)[1], user_dbs)
      found[key] = user_dbs, likely, bool(picked)
  return found


def for_a_few(me):
  """Those that aren't there for anybody else, not even with the address."""
  pages = []
  menu = 'the account menu'
  if family_person():
    who = 'Only whoever is in it, not the other admins'
    url, image = flask.url_for('family'), flask.url_for('og_family')
    pages.append(Page('The family', url, 'house-heart', image, who=who, ways=[menu], link=''))
    url, ways = flask.url_for('family_space_view'), ['the top of the family page']
    pages.append(
      Page('The family in space', url, 'rocket-takeoff', image, who=who, ways=ways, link='')
    )
    url, ways = flask.url_for('family_cohorts_view'), ['the cards of the family page']
    name, icon = 'The generations of the family', 'diagram-3'
    pages.append(Page(name, url, icon, image, who=who, ways=ways, link=''))
    people, whoever = at_home()
    if on_stage(whoever, people):
      url, ways = flask.url_for('family_stage'), ['the top of the family page']
      name = 'The theatre of the family'
      pages.append(Page(name, url, 'mask', image, who=who, ways=ways, link=''))
    url, ways = flask.url_for('family_tour'), ['the invitations', 'the footer of its guests']
    name, icon = 'The family tour', 'signpost-split'
    pages.append(Page(name, url, icon, image, who=who, ways=ways, link=''))
  if list_keeper():
    url, ways = flask.url_for('family_homes_view'), ['the top of the family page']
    name, who = 'The houses of the families', 'Only who opens them, and the head of the families'
    pages.append(Page(name, url, 'houses', image, who=who, ways=ways, link=''))
  if has_streams():
    url, ways = flask.url_for('stream_wall'), [menu, 'the page of a member']
    image = og_page_url('default')
    pages.append(Page('Google Photos', url, 'images', image, who='Only you', ways=ways, link=''))
  if branches.listens(me) and annex.is_in(me):
    url, image = flask.url_for('annex'), og_page_url('default')
    who = 'Only you and whoever you gave it to'
    pages.append(Page('The door', url, 'door-closed', image, who=who, ways=[menu], link=''))
  if way_to_pact():
    who, image = 'Only you and whoever you have it with', contracts.graph()['og_image']
    pages.append(
      Page('The word', flask.url_for('pact'), 'sign-stop', image, who=who, ways=[menu], link='')
    )
  if can_see(me):
    pages.append(
      Page(
        'The vote for the next summit',
        flask.url_for('summit_vote'),
        'check2-square',
        flask.url_for('og_vote'),
        who='Only the founders, their guest star, whoever runs the summits and the admins',
        ways=['the summits', 'the header'],
      )
    )
  if academy_store.branch():
    who, ways = 'Only whoever runs that part of it, and the admins', ['the page of the Academy']
    for desk in (BENCH, COURTS):
      name = 'The bench of the Academy' if desk is BENCH else 'The courts of the Academy'
      url = flask.url_for(desk.endpoint)
      pages.append(Page(name, url, desk.icon, picture_url(), who=who, ways=ways, link=''))
  who = 'Only whoever is in, and the admins'
  url, image = flask.url_for('summit_list'), flask.url_for('og_summits')
  pages.append(Page('Summits', url, 'map', image, who=who, ways=[menu, 'History']))
  url, name = flask.url_for('summit_omerta'), 'The omertà of the summits'
  pages.append(Page(name, url, 'lock', image, who=who, ways=['the summits'], link=''))
  url, name = flask.url_for('summit_camp'), 'The back room of the summits'
  who = 'Only whoever runs them, and the admins'
  pages.append(Page(name, url, 'flag', image, who=who, ways=['the summits'], link=''))
  url, name = flask.url_for('summit_shirt_orders'), 'The T-shirts to order'
  ways = ['the back room of the summits', 'the T-shirts of a summit']
  pages.append(Page(name, url, 'printer', image, who=who, ways=ways, link=''))
  for summit_db in all_summits(apart=True):
    if summit_db.apart:
      ref, who = summit_db.key.id(), 'Only who was there, and the admins'
      url, image = flask.url_for('summit_view', ref=ref), flask.url_for('og_summit', ref=ref)
      pages.append(Page(summit_db.name, url, 'flag', image, who=who, ways=[menu]))
  owner_db = captain_of(clubs.POKER)
  if owner_db:
    who = 'Only %s and the admins' % owner_db.nickname
    name, url, image = 'The cameras', flask.url_for('poker_cameras'), og_page_url('default')
    ways = ['the camera in the card room', 'the screens in the back room']
    pages.append(Page(name, url, 'camera-video', image, who=who, ways=ways, link=''))
  secret = [db for db in poker_store.recent() if db.secret and poker_store.shows_to(me, db)]
  for night_db in poker_store.rehearsals(me) + secret:
    invited = ', whoever they invite' if not night_db.rehearsal else ''
    who = 'Only its host%s and the admins' % invited
    name, url, image = admin_name(night_db), night_url(night_db), night_picture(night_db)
    pages.append(Page(name, url, 'suit-spade', image, who=who, ways=['the Poker page'], link=''))
  return pages


def words_to(url):
  """The easter egg words that open a page."""
  words = [eggs.EGGS[key].name for key in eggs.WORDS if eggs.EGGS[key].url == url]
  if not words:
    return []
  return ['the easter egg word%s %s' % ('s' if len(words) > 1 else '', ' and '.join(words))]


# Whose icon a tribute has, when it isn't the one of tennis.
TRIBUTE_CLUBS = {
  **{one.key: 'chess' for one in legends.CHESS},
  'gus': 'poker',
  'kipchoge': 'marathon',
}


def tributes():
  photos = set(RIVAL_PAGES.values())
  flags = {side.legend for side in bet.SIDES}
  pages = []
  for key, one in legends.ALL.items():
    url = flask.url_for('legend', key=key)
    ways = ['their photo in the tour', 'Poures TV'] if key in photos else []
    ways += words_to(url)
    if key in flags:
      ways.append('the flag on a bet')
    if one in legends.CHESS:
      ways.append('the crossover on the other chess page')
    club = TRIBUTE_CLUBS.get(key, 'tennis')
    image = flask.url_for('og_legend', key=key)
    pages.append(Page(one.name, url, '/p/img/clubs/%s.svg' % club, image, ways=ways))
  for name, endpoint, image, club in (
    ('Magnus × Garry', 'legend_crossover', 'og_crossover', 'chess'),
    ('Big 3', 'legend_big3', 'og_big3', 'tennis'),
  ):
    url, icon = flask.url_for(endpoint), '/p/img/clubs/%s.svg' % club
    pages.append(Page(name, url, icon, flask.url_for(image), ways=words_to(url)))
  for name, endpoint, image, icon in (
    ('Pablo Picasso', 'legend_picasso', 'og_picasso', 'palette'),
    ('Daniel Day-Lewis', 'legend_day_lewis', 'og_day_lewis', 'film'),
  ):
    url = flask.url_for(endpoint)
    pages.append(Page(name, url, icon, flask.url_for(image), ways=words_to(url)))
  return pages


def the_rest():
  teapot = ['/coffee/', 'the easter egg words %s' % ' and '.join(eggs.TEAPOT_WORDS[:2])]
  url_for = flask.url_for
  return [
    Page('418, I’m a teapot', url_for('teapot'), 'cup-hot', url_for('og_teapot'), ways=teapot),
    Page(
      'Easter eggs',
      url_for('egg_page'),
      'egg',
      url_for('og_eggs'),
      who='Only whoever found half of them, and the admins',
      ways=['their badge'],
      link='',
    ),
    Page(
      'Privacy',
      url_for('privacy'),
      'file-lock2',
      url_for('og_privacy'),
      ways=['the guide', 'Google’s sign-in'],
    ),
  ]


def demos():
  slam_db, night_db = slam_store.demo(), poker_store.demo()
  pages = []
  if slam_db:
    url = flask.url_for('slam_view', ref=slam_db.ref)
    pages.append(Page(slam_db.name, url, 'diagram-3', og_page_url('slam-view')))
  if night_db:
    url, image = night_url(night_db), night_picture(night_db)
    pages.append(Page('Demo poker night', url, 'suit-spade', image))
  pages.append(
    Page(
      'The Bulldogs with potatoes',
      flask.url_for('bulldogs_demo'),
      '/p/img/clubs/bulldogs.svg',
      flask.url_for('og_bulldogs'),
      who='Only whoever runs the club, and the admins',
      ways=['the page of the club'],
      link='',
    )
  )
  return pages


@asking_once()
def hidden_pages():
  """[(what they are, a word about them, the pages)], for the Admin home too."""
  me = viewer()
  groups = [
    ('Personal', 'About one of us, or two.', personal(me)),
    ('Only for a few', 'For everybody else the address leads nowhere.', for_a_few(me)),
    (
      'Tributes',
      'To the great ones of tennis, chess, poker, the marathon, painting and cinema. '
      'Search engines find them.',
      tributes(),
    ),
    ('Demos', 'They tell nobody and count for nothing.', demos()),
    ('The rest', '', the_rest()),
  ]
  return [(group, about, list(map(with_link, pages))) for group, about, pages in groups if pages]


def with_link(page):
  return page if page.link is not None else page._replace(link=util.site_root() + page.url)


app.jinja_env.globals['hidden_pages'] = hidden_pages


def years():
  """(year, whoever has slides for it): the one the admins may look at last."""
  today = slam_store.today()
  year = my_year.tree_year(today) or today.year - 1
  user_dbs = [db for db in ndb.get_multi(list(players_of(year))) if db and db.active]
  return year, sorted(user_dbs, key=lambda db: db.nickname.lower())


@app.route('/admin/hidden/')
@auth.admin_required
def admin_hidden():
  year, user_dbs = years()
  return flask.render_template(
    'admin/admin_hidden.html',
    title='Hidden pages',
    html_class='admin-hidden',
    back_url_for='admin',
    groups=hidden_pages(),
    year=year,
    year_dbs=user_dbs,
    longest=LONGEST,
    form=TapForm(),
    picks=picks(viewer()),
    # What a new file is for, as its page is called here.
    files=[
      (key, names_of(key)[0] or ABOUT[key][0], file)
      for key, file in page_files.waiting(viewer()).items()
    ],
    ideas=secret_pages.some_words(60),
  )
