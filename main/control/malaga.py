"""/academy/malaga/, the summer camp of the Academy (malaga.py). It is for everybody, and like the
page of the Academy it is there while the Academy has a branch. It only reads."""

import flask

import i18n
import malaga

from main import app
from .academy import branch_or_404
from .og import scene
from .og import scene_url

TITLE = 'Poures Summer Camp'
LINE = 'Χώμα στα παπούτσια, άμμος στην τσάντα.'


@app.route('/academy/malaga/')
def academy_malaga():
  branch_or_404()
  return flask.render_template(
    'academy/malaga.html',
    html_class='academy-page',
    title=TITLE,
    description=i18n.gettext(LINE),
    og_image=scene_url('og_malaga'),
    line=LINE,
    malaga=malaga,
  )


@app.route('/og/academy/malaga.jpg')
def og_malaga():
  branch_or_404()
  return scene('malaga', TITLE, 'Μάλαγα, Ισπανία', LINE)
