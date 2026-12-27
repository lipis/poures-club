"""A member's own year in review: the slides (/2026/mine/, and /2026/<username>/
for everyone else), the picture to share and the archive of their years
(/years/). See my_year.py."""

import collections
import re
import zlib

import flask

import auth
import avatars
import config
import former
import i18n
import match_cache
import model
import my_year
import og_image
import slam_store
import summits
import util
import year_story

from main import app
from .og import png
from .review import review_of


def stats_of(user_key, year):
  """Their numbers of a year (review.year_review), or None."""
  story = review_of(year)
  return next((st for st in story['players'] if st['player'] == user_key), None) if story else None


def players_of(year):
  """The keys of everyone who has slides for a year."""
  story = review_of(year) if year else None
  return {st['player'] for st in story['players']} if story else set()


def years_of(user_db):
  """The years they played and may look at, newest first."""
  if not user_db or not user_db.key:
    return []
  played = match_cache.cached(
    'my_years:%s' % user_db.key.id(),
    lambda: sorted({m.date.year for m in match_cache.player_matches(user_db.key)}, reverse=True),
  )
  return [year for year in played if my_year.can_open(user_db, year, slam_store.today())]


def has_years(user_db):
  return bool(years_of(user_db))


def year_card():
  """The year the homepage offers them, or None: it is out of the spotlight,
  they didn't play, they saw it already or said no."""
  user_db = auth.current_user_db() if auth.is_logged_in() else None
  year = my_year.featured(slam_store.today())
  if not user_db or not year or year in (user_db.year_seen, user_db.year_hidden):
    return None
  return year if year in years_of(user_db) else None


app.jinja_env.globals['has_years'] = has_years
app.jinja_env.globals['year_card'] = year_card


def _count(n, one, many):
  return i18n.plural(n, one, many).format(n=i18n.format_number(n))


def top_surface(user_key, year):
  """(surface, matches) they played most on that year."""
  counts = collections.Counter(
    m.surface or 'hard' for m in match_cache.player_matches(user_key) if m.date.year == year
  )
  return counts.most_common(1)[0]


def words_of(user_db, stats, year):
  """Everything the slides say, in the reader's language."""
  num, day = i18n.format_number, i18n.format_date
  rival_db = former.member(stats['rival']['player'])
  words = {
    'year': year,
    'next_year': year + 1,
    'name': user_db.nickname or user_db.name,
    'matches': _count(stats['matches'], '1 αγώνας', '{n} αγώνες'),
    'sets': _count(stats['sets_won'] + stats['sets_lost'], '1 σετ', '{n} σετ'),
    'days': _count(stats['days'], '1 μέρα', '{n} μέρες'),
    'month': i18n.gettext(summits.MONTHS[stats['best_month'] - 1]),
    'wins': _count(stats['wins'], '1 νίκη', '{n} νίκες'),
    'rate': num(stats['win_rate']),
    'sets_won': num(stats['sets_won']),
    'sets_lost': num(stats['sets_lost']),
    'peak': num(stats['peak_elo']),
    'peak_date': day(stats['peak_date']),
    'start': num(stats['start_elo']),
    'end': num(stats['end_elo']),
    'streak': stats['best_streak'],
    'rival': rival_db.nickname,
    'rival_matches': _count(stats['rival']['matches'], '1 αγώνας', '{n} αγώνες'),
  }
  if stats['best_run']:
    words['run_from'] = day(stats['best_run'][0][0])
    words['run_to'] = day(stats['best_run'][-1][0])
  if stats['best_win']:
    words['beaten'] = former.member(stats['best_win']['opponent']).nickname
    words['beaten_elo'] = num(stats['best_win']['elo'])
    words['win_date'] = day(stats['best_win']['date'])
  return words


def picture_parts(user_db, stats, year):
  """What the picture says, in the reader's language: all that
  year_story.story() takes but the photos and the address."""
  _ = i18n.gettext
  num = i18n.format_number
  surface, on_it = top_surface(user_db.key, year)
  rival = stats['rival']
  change = int(round(stats['change']))
  return dict(
    year=year,
    name=user_db.nickname or user_db.name,
    line='Elo %s (%s%s)' % (num(stats['end_elo']), '+' if change > 0 else '', num(change)),
    surface=surface,
    tiles=[
      (num(stats['matches']), i18n.plural(stats['matches'], 'αγώνας', 'αγώνες')),
      (num(stats['wins']), i18n.plural(stats['wins'], 'νίκη', 'νίκες')),
      (num(stats['peak_elo']), _('Ψηλότερο Elo')),
      (num(stats['best_streak']), _('Καλύτερο σερί')),
    ],
    rival=former.member(rival['player']).nickname,
    rival_line='%s · %s'
    % (_('Αντίπαλος της χρονιάς'), _count(rival['matches'], '1 αγώνας', '{n} αγώνες')),
    rival_score='%d–%d' % (rival['wins'], rival['losses']),
    facts='%s · %s'
    % (
      _count(stats['sets_won'] + stats['sets_lost'], '1 σετ', '{n} σετ'),
      _count(stats['days'], '1 μέρα τένις', '{n} μέρες τένις'),
    ),
    ground='%s: %s' % (i18n.surface_name(surface), _count(on_it, '1 αγώνας', '{n} αγώνες')),
    brand=config.BRAND_NAME,
  )


def _year_of(user_db, year):
  """(member, their numbers) or the 404 of a year they didn't play, or that
  whoever is looking can't open yet."""
  viewer_db = auth.current_user_db()
  stats = None
  if user_db and my_year.can_open(viewer_db, year, slam_store.today()):
    stats = stats_of(user_db.key, year)
  if not stats:
    flask.abort(404)
  return user_db, stats


@app.route('/<int(min=2000, max=2100):year>/mine/', endpoint='my_year')
@auth.login_required
def my_year_slides(year):
  return _slides(auth.current_user_db(), year)


@app.route('/<int(min=2000, max=2100):year>/<username>/')
def member_year(year, username):
  """Anyone's year, as they see it themselves. Hidden: nothing on the site
  links here, and search engines are told to leave it out."""
  response = flask.make_response(_slides(model.User.get_by('username', username), year))
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


def _slides(user_db, year):
  user_db, stats = _year_of(user_db, year)
  viewer_db = auth.current_user_db()
  mine = bool(viewer_db) and user_db.key == viewer_db.key
  # Closing goes back to where they came from: the trees, the hidden pages, their archive.
  came_from = {'admin': 'user_list', 'hidden': 'admin_hidden'}.get(flask.request.args.get('from'))
  if came_from and viewer_db and viewer_db.admin:
    close_url = flask.url_for(came_from)
  elif mine:
    close_url = flask.url_for('my_years')
  else:
    close_url = flask.url_for('year_review', year=year)
  festive = my_year.featured(slam_store.today()) == year
  early = not my_year.is_ready(year, slam_store.today())
  won = my_year.awards(review_of(year), user_db.key)
  words = words_of(user_db, stats, year)
  parts = picture_parts(user_db, stats, year)
  rival_db = former.member(stats['rival']['player'])
  seen = '%r|%s|%s' % (
    sorted(parts.items(), key=lambda item: item[0]),
    avatars.version(user_db),
    avatars.version(rival_db) if not getattr(rival_db, 'former', False) else '',
  )
  version = '%08x' % (zlib.crc32(seen.encode('utf-8')) & 0xFFFFFFFF)
  picture = dict(year=year, lang=i18n.get_lang(), v=version)
  if not mine:
    picture['username'] = user_db.username
  picture_view = 'my_year_picture' if mine else 'member_year_picture'
  # The QR code on their own card, once whoever scans it may look.
  card_link = ''
  if mine and not early:
    their_year = flask.url_for('member_year', year=year, username=user_db.username)
    card_link = util.site_root() + their_year
  return flask.render_template(
    'my_year.html',
    html_class='tour-page my-year',
    title=i18n.gettext('Το {year} σου με τους Πουρέδες', year=year),
    og_image=flask.url_for('og_member_year', year=year, username=user_db.username),
    og_image_alt=user_db.name,
    year=year,
    me=user_db,
    mine=mine,
    close_url=close_url,
    stats=stats,
    slides=my_year.slides(stats, won=won, festive=festive, live=year == slam_store.today().year),
    words=words,
    won=won,
    rival_db=rival_db,
    beaten_db=former.member(stats['best_win']['opponent']) if stats['best_win'] else None,
    run_dbs=[former.member(key) for _day, key in stats['best_run']],
    chart=my_year.chart([stats['start_elo']] + stats['path']),
    early=early,
    card_link=card_link,
    story_url=flask.url_for(picture_view, **picture),
    story_download=flask.url_for(picture_view, download=1, **picture),
    story_file='poures-%d.png' % year,
    page_url=util.site_root()
    + flask.url_for('year_review', year=year)
    + ('#p-%s' % user_db.username if user_db.is_player else ''),
  )


@app.route('/<int(min=2000, max=2100):year>/mine/story.png')
@auth.login_required
def my_year_picture(year):
  return _picture(auth.current_user_db(), year)


@app.route('/<int(min=2000, max=2100):year>/<username>/story.png')
def member_year_picture(year, username):
  response = _picture(model.User.get_by('username', username), year)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/<int(min=2000, max=2100):year>/<username>/link.png')
def og_member_year(year, username):
  """The picture of a link to the slides: whose year, and its numbers."""
  user_db, stats = _year_of(model.User.get_by('username', username), year)
  num = i18n.format_number
  picture = og_image.player_card(
    user_db.name,
    nickname=user_db.nickname,
    photo=avatars.one(user_db),
    stats=[
      ('Αγώνες', num(stats['matches'])),
      ('Νίκες', num(stats['wins'])),
      ('Σετ', '%d-%d' % (stats['sets_won'], stats['sets_lost'])),
      ('Elo', num(stats['end_elo'])),
    ],
    subtitle='Η χρονιά στο τένις',
    kicker='Ανασκόπηση %d' % year,
    brand=config.BRAND_NAME,
  )
  return png(picture, 3600, private=True)


def _picture(user_db, year):
  """The picture at the end (year_story.py): tall, for an Instagram story.
  lang: the language it is written in; download: sent as a file to keep."""
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args.get('lang')
  user_db, stats = _year_of(user_db, year)
  rival_db = former.member(stats['rival']['player'])
  photos = avatars.many([user_db, rival_db])
  data = year_story.story(
    photo=photos.get(user_db.key.id()),
    rival_photo=photos.get(rival_db.key.id()),
    link=re.sub(r'^www\.', '', flask.request.host),
    **picture_parts(user_db, stats, year),
  )
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  response.headers['Cache-Control'] = 'private, max-age=%d' % (
    86400 if flask.request.args.get('v') else 300
  )
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="poures-%d.png"' % year
  return response


@app.route('/<int(min=2000, max=2100):year>/mine/<any(seen, no):answer>/', methods=['POST'])
@auth.login_required
def my_year_answer(year, answer):
  """They started the slides (seen), or closed the homepage card (no)."""
  user_db, _stats = _year_of(auth.current_user_db(), year)
  name = 'year_seen' if answer == 'seen' else 'year_hidden'
  if (getattr(user_db, name) or 0) < year:
    setattr(user_db, name, year)
    user_db.put()
  return flask.jsonify({'state': answer})


@app.route('/years/')
@auth.login_required
def my_years():
  """The archive: every year they played, each with its slides."""
  user_db = auth.current_user_db()
  return flask.render_template(
    'my_years.html',
    html_class='my-years',
    title='Οι χρονιές σου',
    years=[(year, stats_of(user_db.key, year)) for year in years_of(user_db)],
  )
