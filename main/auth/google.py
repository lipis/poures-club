import logging

import flask

import auth
import config
import greek_spelling
import model
import util

from main import app

# Google's current OpenID Connect sign-in: the endpoints come from Google's
# discovery document, and the signed id_token carries who signed in.
# select_account always shows Google's account chooser.
google_config = dict(
  server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
  client_id=lambda: config.CONFIG_DB.google_client_id,
  client_secret=lambda: config.CONFIG_DB.google_client_secret,
  client_kwargs={'scope': 'openid email profile', 'prompt': 'select_account'},
)

google = auth.create_oauth_app(google_config, 'google')

# Google knows one address to come back to, so it is also the one for whoever was
# asked for more than who they are. What is in their session while Google asks them,
# and the page that takes it from there.
PERMISSIONS = {
  'google_photos_state': 'google_photos_back',  # control/google_photos.py
  'google_contacts_state': 'user_contacts_back',  # control/google_contacts.py
  'contact_pick_state': 'contacts_sheet_back',  # control/contact_pick.py
  'family_contacts_state': 'family_contacts_back',  # control/family_contacts.py
}

KNOWS = 'google_knows'  # in the session: the permissions they have said yes to


def heads_up(permission, why):
  """The page before Google's own, the first time on a device: `why` it is about to ask.
  None once they have seen it, or have said yes before. It sends the same form again."""
  if flask.request.form.get('told') or permission in flask.session.get(KNOWS, []):
    return None
  return flask.render_template(
    'auth/google_asks.html',
    html_class='google-asks',
    title='Google',
    why=why,
    back=util.get_next_url() or flask.url_for('welcome'),
  )


def said_yes(permission):
  flask.session[KNOWS] = sorted({permission, *flask.session.get(KNOWS, [])})


@app.route('/api/auth/callback/google/')
def google_authorized():
  for name, back in PERMISSIONS.items():
    asked = flask.session.get(name)
    if asked and asked['state'] == flask.request.args.get('state'):
      return flask.redirect(flask.url_for(back, **flask.request.args))
  try:
    token = google.authorize_access_token()
    me = token.get('userinfo') or google.userinfo(token=token)
  except Exception as error:  # also when Google can't be reached
    if flask.request.args.get('error') != 'access_denied':
      logging.warning('google sign-in: %r', error)
      return auth.not_signed_in('Η είσοδος δεν πέτυχε. Δοκίμασε ξανά.')
    return auth.not_signed_in('Δεν μπήκες ακόμα. Όποτε θέλεις, πάτα ξανά το κουμπί του Google.')

  auth_id, email, verified = google_account(me)
  response = auth.guest_sign_in(auth_id, email, verified, google_name(me), google_picture(me))
  if response:
    return response
  user_db = retrieve_user_from_google(me)
  if user_db:
    # Kept fresh on every Google sign-in; an uploaded photo still wins.
    user_db.google_photo = google_picture(me)
  return auth.signin_user_db(user_db)


@app.route('/signin/google/')
def signin_google():
  return auth.signin_oauth(google)


def google_picture(response):
  """The profile picture URL Google sent, '' if none (or not https)."""
  picture = response.get('picture') or ''
  return picture if picture.startswith('https://') else ''


def google_name(response):
  """Their name as we write it, in Greek when it is a Greek one (greek_spelling.py). Where they
  are only helps to tell, and nobody keeps it."""
  name = response.get('name', '')
  if not name:
    given_name = response.get('given_name', '')
    family_name = response.get('family_name', '')
    name = ' '.join([given_name, family_name]).strip()
  if not name:
    return 'google_user_%s' % google_account(response)[0]
  return greek_spelling.proper(name, flask.request.headers.get('X-Appengine-Country'))


def google_account(response):
  """(auth id, email, whether Google verified it)."""
  # OpenID 'sub' is the same Google account id the old v1 'id' was.
  auth_id = 'google_%s' % (response.get('sub') or response['id'])
  email = response.get('email', '')
  verified = bool(email) and response.get('email_verified', response.get('verified_email', True))
  return auth_id, email, bool(verified)


def retrieve_user_from_google(response):
  # Only an address Google verified can join an existing member's account.
  auth_id, email, verified = google_account(response)
  user_db = model.User.get_by('auth_ids', auth_id)
  if user_db:
    if verified:
      user_db.take_google_email(email)  # signin_user_db saves it
    return user_db

  name = google_name(response)
  return auth.create_user_db(
    auth_id=auth_id,
    name=name,
    email=email,
    verified=verified,
    given_name=response.get('given_name', ''),
  )
