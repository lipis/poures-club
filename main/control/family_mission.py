"""What the small ones of a family find on their mission (family_patch.py). The rockets and the
films send it by themselves (site/family-mission.ts), so nobody has to say that they are done."""

from datetime import datetime

import flask

import family_missions
import family_patch
import slam_store

from main import app
from .family import at_home
from .family import family_only
from .family import small_too


@app.route('/family/mission/', methods=['POST'])
@family_only
@small_too
def family_mission():
  """{"found": the key of a task} of the mission that they are on now."""
  people, me = at_home()
  kids = family_missions.finds(me, people, slam_store.today())
  found = (flask.request.get_json(silent=True) or {}).get('found')
  if not kids or found not in [task.key for task in family_patch.current().tasks]:
    flask.abort(404)
  return flask.jsonify(done=family_missions.sew(kids, found, datetime.utcnow(), by=me.id))
