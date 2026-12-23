"""The hidden tributes: /rafa/, /roger/, /nole/, /fedal/ and, for chess,
/magnus/, /kasparov/ and /crossover/, the two together (legends.py), and
/big3/, the three against each other (big3.py). Nothing on the site links to
them but the players' photos in the tour, and search engines are told to leave
them out."""

import flask

import big3
import config
import i18n
import legends
import og_image

from main import app
from .og import png


def translated(positions):
  """The positions of a game for the page, their texts in its language."""
  return [{**one, 'text': i18n.gettext(one['text']) if one['text'] else ''} for one in positions]


@app.route('/rafa/', defaults={'key': 'rafa'})
@app.route('/roger/', defaults={'key': 'roger'})
@app.route('/nole/', defaults={'key': 'nole'})
@app.route('/fedal/', defaults={'key': 'fedal'})
@app.route('/magnus/', defaults={'key': 'magnus'})
@app.route('/kasparov/', defaults={'key': 'kasparov'})
def legend(key):
  one = legends.ALL[key]
  crossover = legends.crossover(one)
  photos = list(one.photos)  # all that the page shows, for their credits
  if crossover:
    photos += [legends.ALL[k].photos[1] for k, _, _ in legends.CROSSOVER.sides if k != key]
  response = flask.make_response(
    flask.render_template(
      'legend.html',
      html_class='legend-page',
      title=one.name,
      description=i18n.gettext(one.line),
      og_image=flask.url_for('og_legend', key=key),
      legend=one,
      crossover=crossover,
      photos=photos,
      legends=legends,
      translated=translated,
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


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


@app.route('/og/legend/<any(rafa, roger, nole, fedal, magnus, kasparov):key>.png')
def og_legend(key):
  one = legends.ALL[key]
  shout = one.shout or '%d-%d' % legends.FEDAL_SCORE
  return png(og_image.legend_card(key, one.name, shout, one.look, config.BRAND_NAME), 86400)


@app.route('/crossover/')
def legend_crossover():
  response = flask.make_response(
    flask.render_template(
      'crossover.html',
      html_class='legend-page',
      title='Magnus × Garry',
      description=i18n.gettext(legends.CROSSOVER.line),
      og_image=flask.url_for('og_crossover'),
      legends=legends,
      photos=[legends.ALL[key].photos[1] for key, _, _ in legends.CROSSOVER.sides],
      translated=translated,
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/og/legend/crossover.png')
def og_crossover():
  # Garry's is his page's photo, only his side of it.
  names = [('magnus.jpg', 'night', 'Magnus'), ('garry.jpg', 'red', 'Garry')]
  return png(og_image.crossover_card(names, config.BRAND_NAME), 86400)


@app.route('/big3/')
def legend_big3():
  response = flask.make_response(
    flask.render_template(
      'big3.html',
      html_class='legend-page',
      title='Big 3',
      description=i18n.gettext('Rafa, Roger και Nole, όλοι εναντίον όλων.'),
      og_image=flask.url_for('og_big3'),
      big3=big3,
      legends=legends,
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/big-3/')
def legend_big_3():
  return flask.redirect(flask.url_for('legend_big3'))


@app.route('/og/legend/big3.png')
def og_big3():
  rows = [(row['key'], big3.NAMES[row['key']], row['wins'], row['losses']) for row in big3.table()]
  return png(og_image.big3_card(rows, config.BRAND_NAME), 86400)
