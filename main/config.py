# coding: utf-8

from datetime import datetime
import calendar
import os
import re

# GAE_ENV is 'standard' on App Engine (Python 3 runtimes).
PRODUCTION = os.environ.get('GAE_ENV', '') == 'standard'
DEBUG = DEVELOPMENT = not PRODUCTION
TESTING = os.environ.get('POURES_TESTING') == '1'
# run.py -s serves the app with in-process App Engine API stubs.
LOCAL_STUBS = TESTING or os.environ.get('POURES_LOCAL_STUBS') == '1'

APPLICATION_ID = (
  os.environ.get('GOOGLE_CLOUD_PROJECT')
  or os.environ.get('GAE_APPLICATION', '').split('~')[-1]
  or 'Testing'
)

# gcloud names versions like 20261217t045000. Use that as the timestamp of the
# deploy (it's used to bust caches of static files).
CURRENT_VERSION_ID = os.environ.get('GAE_VERSION') or APPLICATION_ID
CURRENT_VERSION_NAME = CURRENT_VERSION_ID
_version_match = re.match(r'^(\d{8})t(\d{6})$', CURRENT_VERSION_ID)
if PRODUCTION and _version_match:
  CURRENT_VERSION_DATE = datetime.strptime(CURRENT_VERSION_ID, '%Y%m%dt%H%M%S')
else:
  CURRENT_VERSION_DATE = datetime.utcnow().replace(microsecond=0)
CURRENT_VERSION_TIMESTAMP = calendar.timegm(CURRENT_VERSION_DATE.timetuple())
USER_AGENT = '%s/%s' % (APPLICATION_ID, CURRENT_VERSION_ID)

# Filled by load_config_db() on the first request (see main.py). gae-init keeps
# settings and secrets in one datastore entity (Admin > Config), never in code,
# which is why this repo can be public.
CONFIG_DB_LOADED = False
CONFIG_DB = None
SECRET_KEY = None
RECAPTCHA_PUBLIC_KEY = ''
RECAPTCHA_PRIVATE_KEY = ''
TRUSTED_HOSTS = []


def load_config_db(config_db=None):
  global CONFIG_DB, CONFIG_DB_LOADED, SECRET_KEY, RECAPTCHA_PUBLIC_KEY
  global RECAPTCHA_PRIVATE_KEY, TRUSTED_HOSTS
  import model

  CONFIG_DB = config_db or model.Config.get_master_db()
  SECRET_KEY = CONFIG_DB.flask_secret_key.encode('ascii')
  RECAPTCHA_PUBLIC_KEY = CONFIG_DB.recaptcha_public_key
  RECAPTCHA_PRIVATE_KEY = CONFIG_DB.recaptcha_private_key
  TRUSTED_HOSTS = CONFIG_DB.trusted_hosts
  CONFIG_DB_LOADED = True


DEFAULT_DB_LIMIT = 64  # gae-init's page size for lists and the API.
RECAPTCHA_LIMIT = 8  # Failed sign-ins from one IP (memcache) before reCAPTCHA shows.
SIGNIN_RETRY_LIMIT = 4  # Retries of the memcache compare-and-set counter.
TAG_SEPARATOR = ' '  # gae-init leftover (util.parse_tags), unused here.
# A rank at or above this means off the ranking (inactive for too long);
# MAX_PLAYERS ** 2 means no Elo yet, so they sort last (task.calculate_rank).
MAX_PLAYERS = 1000

# Public address used for canonical links, Open Graph and the sitemap.
CANONICAL_ROOT = 'https://poures.club'
DEFAULT_DESCRIPTION = u'Βαθμολογία Elo, αγώνες και κανόνες του Poures Club, του τένις κλαμπ για φίλους.'
