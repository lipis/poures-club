"""/academy/malaga/, the summer camp of the Academy (malaga.py). It is for everybody, and like the
page of the Academy it is there while the Academy has a branch. It only reads."""

import flask

import i18n
import malaga

from main import app
from .academy import branch_or_404
from .academy import picture_url

LINE = 'Χώμα στα παπούτσια, άμμος στην τσάντα.'


@app.route('/academy/malaga/')
def academy_malaga():
  branch_or_404()
  return flask.render_template(
    'academy/malaga.html',
    html_class='academy-page',
    title='Poures Summer Camp',
    description=i18n.gettext(LINE),
    og_image=picture_url(),
    og_image_alt='Poures Academy',
    line=LINE,
    malaga=malaga,
  )
