# coding: utf-8
"""Local development server for the Python 3 version of Poures Club.

dev_appserver.py doesn't run the Python 3 runtime with the bundled services,
so this serves the Flask app with in-process App Engine API stubs instead:

* Datastore, memcache, mail, users and task queue stubs from
  appengine-python-standard. The datastore is saved in temp/storage/.
* Deferred tasks (the Elo recalculation) run in a background thread.
* /_ah/login lets you sign in as any email, optionally as an admin, the same
  way the old dev_appserver did.
* /p/... serves main/static/ like app.yaml does.

Run it with `python run.py -s` (or `gulp`).
"""

import argparse
import html
import os
import sys
import threading
import time
import uuid
import warnings
from urllib.parse import parse_qs
from urllib.parse import quote
from urllib.parse import urlencode

ROOT = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(ROOT, 'main')
STORAGE = os.path.join(ROOT, 'temp', 'storage')
LOGIN_COOKIE = 'dev_appserver_login'

warnings.simplefilter('ignore', SyntaxWarning)
os.environ['POURES_LOCAL_STUBS'] = '1'
os.environ.setdefault('GOOGLE_CLOUD_PROJECT', 'poures-local')
os.environ.setdefault('AUTH_DOMAIN', 'gmail.com')
sys.path.insert(0, MAIN)

from google.appengine.ext import deferred  # noqa: E402
from google.appengine.ext import ndb  # noqa: E402
from google.appengine.ext import testbed  # noqa: E402
from werkzeug.middleware.shared_data import SharedDataMiddleware  # noqa: E402
from werkzeug.serving import run_simple  # noqa: E402

LOCK = threading.RLock()


def activate_stubs():
  os.makedirs(STORAGE, exist_ok=True)
  bed = testbed.Testbed()
  bed.activate()
  bed.setup_env(overwrite=True, app_id=os.environ['GOOGLE_CLOUD_PROJECT'])
  bed.init_datastore_v3_stub(
    datastore_file=os.path.join(STORAGE, 'datastore.db'),
    save_changes=True,
    auto_id_policy='scattered',
  )
  bed.init_memcache_stub()
  bed.init_mail_stub()
  bed.init_user_stub(login_url='/_ah/login?continue=%s', logout_url='/_ah/login?continue=%s')
  bed.init_app_identity_stub()
  bed.init_urlfetch_stub()
  bed.init_taskqueue_stub(root_path=MAIN)
  return bed


def run_tasks_forever(bed):
  taskqueue = bed.get_stub(testbed.TASKQUEUE_SERVICE_NAME)
  while True:
    time.sleep(0.5)
    with LOCK:
      for queue in taskqueue.GetQueues():
        for task in taskqueue.get_filtered_tasks(queue_names=queue['name']):
          taskqueue.DeleteTask(queue['name'], task.name)
          try:
            ndb.get_context().clear_cache()
            if task.url.startswith('/_ah/queue/deferred'):
              deferred.run(task.payload)
          except deferred.PermanentTaskFailure as error:
            print('Deferred task failed: %s' % error)
          except Exception as error:  # keep the runner alive
            print('Task %s failed: %r' % (task.name, error))


def parse_login_cookie(environ):
  for part in environ.get('HTTP_COOKIE', '').split(';'):
    name, _, value = part.strip().partition('=')
    if name == LOGIN_COOKIE and value:
      email, _, admin = value.partition(':')
      return email.replace('%40', '@'), admin == 'True'
  return None, False


def login_page(environ, start_response):
  query = parse_qs(environ.get('QUERY_STRING', ''))
  continue_url = query.get('continue', ['/'])[0]
  if environ['REQUEST_METHOD'] == 'POST':
    length = int(environ.get('CONTENT_LENGTH') or 0)
    form = parse_qs(environ['wsgi.input'].read(length).decode('utf-8'))
    email = form.get('email', [''])[0].strip()
    admin = 'admin' in form
    if form.get('action', [''])[0] == 'logout' or not email:
      cookie = '%s=; Path=/; Max-Age=0' % LOGIN_COOKIE
    else:
      cookie = '%s=%s:%s; Path=/' % (LOGIN_COOKIE, quote(email), admin)
    start_response('302 Found', [('Location', continue_url), ('Set-Cookie', cookie)])
    return [b'']
  email, admin = parse_login_cookie(environ)
  body = '''<!doctype html><meta charset="utf-8"><title>Local sign in</title>
<style>body{font:16px system-ui;max-width:360px;margin:80px auto}
input,button{font:inherit;padding:6px;margin:6px 0}input[type=email]{width:100%%}</style>
<h2>Local sign in</h2><p>Signed in as: %s</p>
<form method="post"><input type="email" name="email" value="%s" placeholder="you@example.com">
<label><input type="checkbox" name="admin" %s> Sign in as administrator</label><br>
<button name="action" value="login">Sign in</button>
<button name="action" value="logout">Sign out</button></form>''' % (
    html.escape(email or 'nobody'), html.escape(email or 'test@example.com'),
    'checked' if admin or not email else '')
  start_response('200 OK', [('Content-Type', 'text/html; charset=utf-8')])
  return [body.encode('utf-8')]


class LocalAppEngine(object):
  """Sets the per-request App Engine environment the users API reads."""

  def __init__(self, app):
    self.app = app

  def __call__(self, environ, start_response):
    path = environ.get('PATH_INFO', '')
    if path in ('/_ah/login', '/_ah/logout'):
      return login_page(environ, start_response)
    email, admin = parse_login_cookie(environ)
    with LOCK:
      os.environ['USER_EMAIL'] = email or ''
      os.environ['USER_ID'] = str(uuid.uuid5(uuid.NAMESPACE_DNS, email).int)[:21] if email else ''
      os.environ['USER_IS_ADMIN'] = '1' if admin else '0'
      os.environ['HTTP_HOST'] = environ.get('HTTP_HOST', '')
      os.environ['DEFAULT_VERSION_HOSTNAME'] = environ.get('HTTP_HOST', '')
      ndb.get_context().clear_cache()
      return self.app(environ, start_response)


def create_app():
  from main import app
  return SharedDataMiddleware(LocalAppEngine(app.wsgi_app), {
    '/p': os.path.join(MAIN, 'static'),
    '/favicon.ico': os.path.join(MAIN, 'static', 'img', 'favicon.ico'),
    '/robots.txt': os.path.join(MAIN, 'static', 'robots.txt'),
    '/manifest.json': os.path.join(MAIN, 'static', 'manifest.json'),
  })


def main():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('-o', '--host', default='127.0.0.1')
  parser.add_argument('-p', '--port', default=8080, type=int)
  args = parser.parse_args()

  bed = activate_stubs()
  threading.Thread(target=run_tasks_forever, args=(bed,), daemon=True).start()
  print('Poures Club on http://%s:%s/ (sign in at /_ah/login)' % (args.host, args.port))
  run_simple(args.host, args.port, create_app(), threaded=True, use_reloader=False)


if __name__ == '__main__':
  main()
