"""The hidden tributes: /rafa/, /roger/, /nole/, /fedal/ (legends.py). Nothing
on the site links to them, and search engines are told to leave them out."""

import flask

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
