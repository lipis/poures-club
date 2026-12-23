"""The hidden tributes: /rafa/, /roger/, /nole/, /fedal/ (legends.py), and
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


@app.route('/rafa/', defaults={'key': 'rafa'})
@app.route('/roger/', defaults={'key': 'roger'})
@app.route('/nole/', defaults={'key': 'nole'})
@app.route('/fedal/', defaults={'key': 'fedal'})
def legend(key):
  one = legends.ALL[key]
  response = flask.make_response(
    flask.render_template(
      'legend.html',
      html_class='legend-page',
      title=one.name,
      description=i18n.gettext(one.line),
      og_image=flask.url_for('og_legend', key=key),
      legend=one,
      legends=legends,
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/novak/')
def legend_novak():
  """Nole by his own name."""
  return flask.redirect(flask.url_for('legend', key='nole'))


@app.route('/og/legend/<any(rafa, roger, nole, fedal):key>.png')
def og_legend(key):
  one = legends.ALL[key]
  shout = one.shout or '%d-%d' % legends.FEDAL_SCORE
  return png(og_image.legend_card(key, one.name, shout, one.look, config.BRAND_NAME), 86400)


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
