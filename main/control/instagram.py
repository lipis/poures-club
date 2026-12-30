"""The question about Instagram (instagram.py): the card on the homepage, and what the other
pages ask before they show anything of it."""

import flask
import flask_wtf
import wtforms

import auth
from i18n import gettext as _
import instagram
import slam_store
import util

from main import app
from .photo import profile_missing

FIRST_DAYS = 7
NOT_A_NAME = 'Δεν μοιάζει με όνομα του Instagram. Είναι εκείνο με το @, χωρίς κενά.'


class InstagramForm(flask_wtf.FlaskForm):
  class Meta:
    # The homepage stays open on a phone for days.
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds

  name = wtforms.StringField(filters=[util.strip_filter])


app.jinja_env.globals['instagram_form'] = InstagramForm
app.jinja_env.globals['instagram_url'] = instagram.url


def valid_name(form, field):
  """For the field of a form: the name in it ends up as instagram.clean() has it."""
  try:
    field.data = instagram.clean(field.data)
  except ValueError:
    raise wtforms.ValidationError(NOT_A_NAME)


@app.template_global('asks_instagram')
def asks_instagram(user_db, today=None):
  """Whether the homepage has the question for this member. It goes before the card about
  their photo and their phone (photo.py): one tap answers it for good, and that card may be
  there for months. Only in somebody's first days the photo and the phone come first. Nobody
  asks whoever is in the lobby."""
  if not user_db or not user_db.active or user_db.in_lobby:
    return False
  if not instagram.unanswered(user_db):
    return False
  days = ((today or slam_store.today()) - user_db.created.date()).days
  return days >= FIRST_DAYS or not profile_missing(user_db)


@app.template_global('has_stories')
def has_stories():
  """Whether whoever is looking has the buttons for Instagram: everybody, but for the members
  who said no."""
  user_db = auth.current_user_db()
  return not (user_db and user_db.instagram_no)


@app.template_global('instagram_tags')
def instagram_tags(user_dbs):
  """Whom they can tag in a picture with these members in it (macro/story.html)."""
  return instagram.tags(user_dbs, auth.current_user_db()) if has_stories() else []


@app.route('/profile/instagram/<any(yes, no, undo):said>/', methods=['POST'])
@auth.login_required
def instagram_answer(said):
  """A tap on the card. Undo takes a no back, and the card is there again."""
  form = InstagramForm()
  if not form.validate_on_submit():
    flask.abort(400)
  home = flask.redirect(flask.url_for('welcome'))
  user_db, name = auth.current_user_db(), ''
  if said == 'yes':
    try:
      name = instagram.clean(form.name.data)
    except ValueError:
      flask.flash(_(NOT_A_NAME), category='danger')
      return home
  elif said == 'undo' and not user_db.instagram_no:
    return home  # they have given their name since
  user_db.instagram, user_db.instagram_no = name, said == 'no'
  user_db.put()
  if said == 'yes':
    flask.flash(_('Έτοιμο, @{name}. Μπήκε παντού.', name=name), category='success')
  elif said == 'no':
    text = _('Εντάξει, πουθενά. Αν αλλάξεις γνώμη, είναι στο προφίλ σου.')
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('instagram_answer', said='undo'))
  return home
