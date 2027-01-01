from datetime import date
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

DEPLOYED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'deployed.txt')


def deploy_stamp(path=DEPLOYED_FILE):
  """When this code was deployed, like 20261217t045000 (UTC), or ''. The deploy
  writes it: all the deploys of a week share one App Engine version."""
  try:
    with open(path, encoding='ascii') as stamp_file:
      return stamp_file.read().strip()
  except OSError:
    return ''


# The name is App Engine's, one per week (2026-w52). The id is new on every
# deploy: it busts the caches of static files, so never use the name for that.
CURRENT_VERSION_NAME = os.environ.get('GAE_VERSION') or APPLICATION_ID
CURRENT_VERSION_ID = (PRODUCTION and deploy_stamp()) or CURRENT_VERSION_NAME
_version_match = re.match(r'^(\d{8})t(\d{6})$', CURRENT_VERSION_ID)
if PRODUCTION and _version_match:
  CURRENT_VERSION_DATE = datetime.strptime(CURRENT_VERSION_ID, '%Y%m%dt%H%M%S')
else:
  CURRENT_VERSION_DATE = datetime.utcnow().replace(microsecond=0)
CURRENT_VERSION_TIMESTAMP = calendar.timegm(CURRENT_VERSION_DATE.timetuple())
USER_AGENT = '%s/%s' % (APPLICATION_ID, CURRENT_VERSION_ID)

# Filled by load_config_db() on the first request (see main.py). gae-init keeps
# settings and secrets in one datastore entity (model.Config), never in code,
# which is why this repo can be public.
CONFIG_DB_LOADED = False
CONFIG_DB = None
SECRET_KEY = None


def load_config_db(config_db=None):
  global CONFIG_DB, CONFIG_DB_LOADED, SECRET_KEY
  import model

  CONFIG_DB = config_db or model.Config.get_master_db()
  SECRET_KEY = CONFIG_DB.flask_secret_key.encode('ascii')
  CONFIG_DB_LOADED = True


# The club (Lipis, 2026-12-22: constants, no longer admin settings).
BRAND_NAME = 'Poures Club'
# Poures started at Dec, Navarinou, Thessaloniki during the Warcraft III
# launch, summer 2002. No exact day is known; the year is what the site shows
# ("since 2002") and the date counts the founders' years.
FOUNDED = date(2002, 7, 1)
FOUNDED_YEAR = FOUNDED.year
# Google Analytics: live site only, so local runs and tests don't count.
ANALYTICS_ID = 'G-6NG13PXF2Y' if PRODUCTION else ''


def founded_years(today):
  """Full years since the founding date."""
  return today.year - FOUNDED.year - ((today.month, today.day) < (FOUNDED.month, FOUNDED.day))


# Tennis ranking (Lipis, 2026-12-22: fixed here, no longer admin settings).
# After changing K_FACTOR or START_ELO run the Elo recalibration on the admin
# page, so older matches follow.
K_FACTOR = 32  # the classic value of chess Elo, the same as our chess and poker
START_ELO = 1500
ACTIVE_DAYS = 60  # no match for this long and a player goes inactive
# Whoever plays their first match from this day on gets their place on the ranking with their
# first win (rating.winless). Nobody from before it loses theirs.
FIRST_WIN_SINCE = date(2027, 1, 1)
EDIT_DAYS = 3  # how long players can fix a match, its day included (0 = admins only)
MAX_SETS = 3  # sets that win a match: best of five at most

DEFAULT_DB_LIMIT = 64  # gae-init's page size for lists and the API.
TAG_SEPARATOR = ' '  # gae-init leftover (util.parse_tags), unused here.
# A rank at or above this means off the ranking (inactive for too long);
# MAX_PLAYERS ** 2 means no Elo or no win yet, so they sort last (task.calculate_rank).
MAX_PLAYERS = 1000

# Public address used for canonical links, Open Graph and the sitemap.
CANONICAL_ROOT = 'https://poures.club'
DEFAULT_DESCRIPTION = (
  'Το Poures Club, μια παρέα που παίζει μαζί: τένις, σκάκι και ό,τι άλλο βρεθεί.'
)
