"""The hidden tributes: /rafa/, /roger/, /nole/, /fedal/, for chess /magnus/,
/kasparov/ and /crossover/, the two together, for poker /gus/, for the marathon
/kipchoge/ (legends.py), /big3/, the three against each other (big3.py), /picasso/
(picasso.py), and for the cinema /day-lewis/ (day_lewis.py). Nothing on the site links
to them but the players' photos in the tour, and for the same ones a billboard on Poures TV
(Lipis, 2026-12-30: tv_figures.py). Search engines find them in the sitemap (Lipis,
2026-12-28)."""

import uuid

import flask

import auth
import big3
import config
import day_lewis
import i18n
import legends
import match_cache
import model
import og_cards
import og_image
import photo
import picasso
import slam_store

from main import app
from .google_photos import Place
from .history import viewer
from .og import drawn
from .og import jpg

# The page with a member next to him (model.LegendPhoto).
WITH_US = 'gus'


def translated(positions):
  """The positions of a game for the page, their texts in its language."""
  return [{**one, 'text': i18n.gettext(one['text']) if one['text'] else ''} for one in positions]


@app.route('/rafa/', defaults={'key': 'rafa'})
@app.route('/roger/', defaults={'key': 'roger'})
@app.route('/nole/', defaults={'key': 'nole'})
@app.route('/fedal/', defaults={'key': 'fedal'})
@app.route('/magnus/', defaults={'key': 'magnus'})
@app.route('/kasparov/', defaults={'key': 'kasparov'})
@app.route('/gus/', defaults={'key': 'gus'})
@app.route('/kipchoge/', defaults={'key': 'kipchoge'})
def legend(key):
  one = legends.ALL[key]
  crossover = legends.crossover(one)
  photos = list(one.photos)  # all that the page shows, for their credits
  if crossover:
    photos += [legends.ALL[k].photos[1] for k, _, _ in legends.CROSSOVER.sides if k != key]
  me = viewer()
  return flask.render_template(
    'legend.html',
    html_class='legend-page',
    title=one.name,
    description=i18n.gettext(one.line),
    og_image=flask.url_for('og_legend', key=key),
    legend=one,
    crossover=crossover,
    with_us=with_us(key),
    can_add=key == WITH_US and me and me.admin,
    photos=photos,
    legends=legends,
    translated=translated,
    today=slam_store.today(),
  )


@app.route('/novak/')
def legend_novak():
  """Nole by his own name."""
  return flask.redirect(flask.url_for('legend', key='nole'))


@app.route('/carlsen/')
def legend_carlsen():
  return flask.redirect(flask.url_for('legend', key='magnus'))


@app.route('/garry/')
def legend_garry():
  return flask.redirect(flask.url_for('legend', key='kasparov'))


@app.route('/hansen/')
def legend_hansen():
  return flask.redirect(flask.url_for('legend', key='gus'))


@app.route('/eliud/')
def legend_eliud():
  return flask.redirect(flask.url_for('legend', key='kipchoge'))


def with_us(key):
  """The photo of one of us with him: who, and the photo itself. None without
  one, or when that member is gone."""
  photo_db = model.LegendPhoto.get_by_id(key) if key == WITH_US else None
  user_db = photo_db and photo_db.user_key.get()
  if not user_db or not user_db.active:
    return None
  return {'user': user_db, 'photo': photo_db}


@app.route('/gus/<version>.jpg')
def legend_photo(version):
  ours = with_us(WITH_US)
  if not ours or ours['photo'].version != version:
    flask.abort(404)
  response = flask.Response(ours['photo'].data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


class WithGus(Place, name='gus'):
  """An admin adds the photo of themselves with him, in the place of the one
  before. The day and the place are read from it."""

  def may_add(self):
    return auth.current_user_db().admin

  def add(self, picked):
    full, _thumb, (width, height) = photo.full_and_thumb(picked.jpeg())
    taken, _hour = picked.taken()
    model.LegendPhoto(
      id=WITH_US,
      user_key=auth.current_user_key(),
      version=uuid.uuid4().hex,
      data=full,
      width=width,
      height=height,
      taken=taken and taken.date(),
      place=photo.described(picked.head),
    ).put()


# The .png ones are the addresses they had until December 2026: links in the chats still
# ask for them.
@app.route('/og/legend/<any(rafa, roger, nole, fedal, magnus, kasparov, gus, kipchoge):key>.png')
@app.route('/og/legend/<any(rafa, roger, nole, fedal, magnus, kasparov, gus, kipchoge):key>.jpg')
def og_legend(key):
  one = legends.ALL[key]
  shout = one.shout or '%d-%d' % legends.FEDAL_SCORE
  card = drawn(og_image.legend_card, key, one.name, shout, one.look, config.BRAND_NAME)
  return jpg(card, 86400)


def our_big2():
  """The Poures' own two of the year: the first two of its Race who are still
  on the ranking, and their sets against each other this year, whoever won
  more first. None before two of them have played."""
  year = slam_store.today().year
  table = slam_store.race(year)
  people = slam_store.people([entry['player'].id() for entry in table])
  two = [
    people[entry['player'].id()]
    for entry in table
    if slam_store.can_play(people[entry['player'].id()])
  ][:2]
  if len(two) < 2:
    return None
  one, other = (player.key for player in two)
  sets = {one: 0, other: 0}
  for day, player1, player2, sets1, sets2, *_ in match_cache.rows():
    if day.year == year and {player1, player2} == {one, other}:
      sets[player1] += sets1
      sets[player2] += sets2
  two.sort(key=lambda player: -sets[player.key])
  return {'year': year, 'players': two, 'sets': [sets[player.key] for player in two]}


@app.route('/crossover/')
def legend_crossover():
  return flask.render_template(
    'crossover.html',
    html_class='legend-page',
    title='Magnus × Garry',
    description=i18n.gettext(legends.CROSSOVER.line),
    og_image=flask.url_for('og_crossover'),
    legends=legends,
    photos=[legends.ALL[key].photos[1] for key, _, _ in legends.CROSSOVER.sides],
    translated=translated,
  )


@app.route('/og/legend/crossover.png')
@app.route('/og/legend/crossover.jpg')
def og_crossover():
  # Garry's is his page's photo, only his side of it.
  names = [('magnus.jpg', 'night', 'Magnus'), ('garry.jpg', 'red', 'Garry')]
  return jpg(drawn(og_image.crossover_card, names, config.BRAND_NAME), 86400)


@app.route('/big3/')
def legend_big3():
  return flask.render_template(
    'big3.html',
    html_class='legend-page',
    title='Big 3',
    description=i18n.gettext('Nole, Rafa και Roger, όλοι εναντίον όλων.'),
    og_image=flask.url_for('og_big3'),
    big3=big3,
    legends=legends,
    ours=our_big2(),
  )


@app.route('/big-3/')
def legend_big_3():
  return flask.redirect(flask.url_for('legend_big3'))


@app.route('/og/legend/big3.png')
@app.route('/og/legend/big3.jpg')
def og_big3():
  rows = [(row['key'], big3.NAMES[row['key']], row['wins'], row['losses']) for row in big3.table()]
  return jpg(drawn(og_image.big3_card, rows, config.BRAND_NAME), 86400)


@app.route('/picasso/')
def legend_picasso():
  return flask.render_template(
    'picasso.html',
    html_class='legend-page',
    title='Pablo Picasso',
    description=i18n.gettext(picasso.LINE),
    og_image=flask.url_for('og_picasso'),
    picasso=picasso,
  )


@app.route('/pablo/')
def legend_pablo():
  return flask.redirect(flask.url_for('legend_picasso'))


@app.route('/og/legend/picasso.jpg')
def og_picasso():
  return jpg(drawn(og_cards.picasso_card, 'Pablo Picasso', '¡Olé!', config.BRAND_NAME), 86400)


@app.route('/day-lewis/')
def legend_day_lewis():
  return flask.render_template(
    'day_lewis.html',
    html_class='legend-page',
    title=day_lewis.NAME,
    description='%s. %s' % (i18n.gettext(day_lewis.TITLE), i18n.gettext(day_lewis.LINE)),
    og_image=flask.url_for('og_day_lewis'),
    day_lewis=day_lewis,
    legends=legends,
  )


@app.route('/ddl/')
def legend_ddl():
  return flask.redirect(flask.url_for('legend_day_lewis'))


@app.route('/og/legend/day-lewis.jpg')
def og_day_lewis():
  return jpg(drawn(og_cards.day_lewis_card, day_lewis.NAME, 'Cut!', config.BRAND_NAME), 86400)
