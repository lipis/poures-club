"""The tribute to Rafael Nadal: /nadal/ (nadal.py has the data)."""

import flask

import config
import i18n
import nadal
import og_image

from main import app
from .og import png


@app.route('/nadal/')
def nadal_page():
  return flask.render_template(
    'nadal.html',
    html_class='nadal-page',
    title='Rafa Nadal',
    description=i18n.gettext('Στην καρδιά μας ο GOAT είναι ένας: Rafa Nadal. ¡Vamos!'),
    og_image=flask.url_for('og_nadal'),
    nadal=nadal,
  )


@app.route('/og/nadal.png')
def og_nadal():
  return png(og_image.nadal_card(brand=config.BRAND_NAME), 86400)
