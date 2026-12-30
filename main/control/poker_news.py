"""THE DAILY PEEL (poker_news.py) on the bar of the pub that the Poker club plays under.

1. The club has every big night on the front page, on its own page (history.club_poker()).
   Its door (history.poker_door()) has whatever the owner of the place let out, and at the
   end of all of them the first edition, which is about the pub.
2. /clubs/poker/news/<ref>/ is one of them, the way it happened. For whoever may not read it
   there is no such page.
3. The owner, or an admin, lets a story out by the back door with one tap, and pulls it back
   in with another: on its page, or from the back room (control/poker_office.py)."""

import flask

import auth
import clubs
from i18n import gettext as _
import poker_news
import poker_paper
import poker_persona
import poker_store

from main import app
from .history import viewer
from .team import TeamTapForm
from .team import tapped_or_400


def holds_the_door(user_db):
  """The owner of the place, and the admins. The founders of the club run it too
  (poker_store.runs_club()), but not what gets out of it."""
  return poker_store.is_member(user_db) and (user_db.admin or clubs.POKER in user_db.owns)


@app.route('/clubs/poker/news/<ref>/')
def poker_edition(ref):
  me, nights = viewer(), poker_store.played()
  inside = poker_store.is_member(me)
  found = poker_paper.papers(nights, poker_persona.players(nights), inside)
  at = next((n for n, paper in enumerate(found) if paper.ref == ref), None)
  if at is None:
    flask.abort(404)
  paper = found[at]
  return flask.render_template(
    'poker/news.html',
    html_class='clubs-page',
    title=paper.head,
    description=paper.lead,
    og_image=flask.url_for('og_poker_door', v=2),
    og_image_alt=_('Μια παμπ στη Νέα Υόρκη, και από κάτω μια κλειστή σιδερένια πόρτα.'),
    paper=paper,
    newer=found[at - 1] if at else None,
    older=found[at + 1] if at + 1 < len(found) else None,
    inside=inside,
    lets_out=holds_the_door(me) and ref != poker_paper.PUB,
    tap=TeamTapForm(),
  )


@app.route('/clubs/poker/news/<ref>/door/', methods=['POST'])
@auth.login_required
def poker_edition_door(ref):
  """Lets the story out, or pulls it back in."""
  tapped_or_400()
  night_db = next((db for db in poker_store.played() if db.ref == ref), None)
  if not night_db or not holds_the_door(auth.current_user_db()) or not poker_news.is_big(night_db):
    flask.abort(404)
  poker_store.let_out(night_db, bool(flask.request.form.get('out')))
  if flask.request.form.get('at') == 'office':
    return flask.redirect(flask.url_for('poker_office') + '#door')
  return flask.redirect(flask.url_for('poker_edition', ref=ref))
