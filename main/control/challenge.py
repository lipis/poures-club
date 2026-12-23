"""Challenges (challenges.py): the quiet /challenges/ page with every live
challenge and the "who to challenge" list, and the challenge, accept and
decline buttons used there, on the homepage and on player pages."""

import flask
import flask_wtf

import auth
import challenges
import club_notify
import i18n
import match_cache
import model

from main import app
from .club_home import ranking_url

_ = i18n.gettext


class ChallengeForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the challenge buttons."""


def challenge_state(viewer_db, user_db, challenge_dbs):
  """What the Challenge button on user_db's page shows to viewer_db:
  None (no button), 'can', 'max', or the challenge between them."""
  if not challenges.can_take_part(viewer_db) or not challenges.can_take_part(user_db):
    return None
  if viewer_db.key == user_db.key:
    return None
  existing = challenges.between(challenge_dbs, viewer_db.key, user_db.key)
  if existing:
    return existing
  if challenges.sent_count(challenge_dbs, viewer_db.key) >= challenges.MAX_SENT:
    return 'max'
  return 'can'


def show_challenges():
  """Whether whoever is looking gets the links to the challenges and hears
  about them."""
  return challenges.can_see(auth.current_user_db())


app.jinja_env.globals.update(
  show_challenges=show_challenges,
  challenge_form=ChallengeForm,
  challenge_reasons=challenges.REASONS,
  challenge_reason=challenges.reason,
  challenge_expires=challenges.expires,
  challenge_max=challenges.MAX_SENT,
)


def _back():
  url = flask.request.form.get('next') or ''
  if not url.startswith('/') or url.startswith('//'):
    url = flask.url_for('challenge_list')
  return flask.redirect(url)


def _tennis_only():
  """Where a member whose clubs are not tennis ends up from a challenge link."""
  flask.flash(_('Προκλήσεις γίνονται μόνο ανάμεσα σε παίκτες της κατάταξης.'), category='warning')
  return flask.redirect(ranking_url())


@app.route('/challenges/')
def challenge_list():
  if not show_challenges():
    return _tennis_only()
  challenge_dbs = challenges.all_challenges()
  me_db = auth.current_user_db()
  me_db = me_db if challenges.can_take_part(me_db) else None
  my_dbs = challenges.mine(challenge_dbs, me_db.key) if me_db else []
  others = [c for c in challenge_dbs if c not in my_dbs]
  opponents = challenges.opponents(me_db) if me_db else []
  return flask.render_template(
    'challenges.html',
    title=_('Προκλήσεις'),
    html_class='challenges',
    description=_('Προκάλεσε σε αγώνα όποιον δεν παίζεις συχνά.'),
    me_db=me_db,
    my_dbs=my_dbs,
    other_dbs=others,
    opponents=opponents,
    busy={c.other(me_db.key) for c in my_dbs} if me_db else set(),
    sent=challenges.sent_count(challenge_dbs, me_db.key) if me_db else 0,
    max_sent=challenges.MAX_SENT,
    expire_days=challenges.EXPIRE_DAYS,
  )


def _safe_next(url):
  return url if url and url.startswith('/') and not url.startswith('//') else ''


@app.route('/challenges/<username>/', methods=['GET', 'POST'])
@auth.login_required
def challenge_create(username):
  """GET: the confirmation step, with how a challenge works. POST: send it."""
  if not show_challenges():
    return _tennis_only()
  me_db = auth.current_user_db()
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  if flask.request.method == 'GET':
    problem = challenges.check(me_db, user_db)
    if not problem:
      together = [
        m
        for m in match_cache.player_matches(me_db.key)
        if user_db.key in (m.player1_key, m.player2_key)
      ]
      return flask.render_template(
        'challenge_confirm.html',
        title=_('Πρόκληση'),
        html_class='challenges challenge-confirm',
        user_db=user_db,
        together=len(together),
        last_played=together[0].date if together else None,
        expire_days=challenges.EXPIRE_DAYS,
        back=_safe_next(flask.request.args.get('next'))
        or flask.url_for('player_profile', username=user_db.username),
      )
  elif not ChallengeForm().validate_on_submit():
    flask.abort(400)
  else:
    problem = challenges.check(me_db, user_db)
  if problem == 'exists':
    flask.flash(_('Υπάρχει ήδη πρόκληση ανάμεσά σας.'), category='warning')
  elif problem == 'max':
    flask.flash(
      _(
        'Έχεις ήδη {n} προκλήσεις σε εκκρεμότητα. Περίμενε να παίξετε ή να σβήσουν.',
        n=challenges.MAX_SENT,
      ),
      category='warning',
    )
  elif problem:
    flask.flash(_('Προκλήσεις γίνονται μόνο ανάμεσα σε παίκτες της κατάταξης.'), category='warning')
  else:
    challenge_db = challenges.create(me_db, user_db)
    club_notify.queue_challenge(challenge_db)
    flask.flash(_('Η πρόκληση για {name} στάλθηκε.', name=user_db.nickname), category='success')
  return _back()


def _my_incoming(challenge_id):
  if not ChallengeForm().validate_on_submit():
    flask.abort(400)
  challenge_db = model.Challenge.get_by_id(challenge_id)
  if not challenge_db or challenge_db.status != 'open':
    flask.flash(_('Αυτή η πρόκληση δεν υπάρχει πια.'), category='warning')
    return None
  if challenge_db.challenged_key != auth.current_user_key():
    flask.abort(403)
  return challenge_db


@app.route('/challenges/<int:challenge_id>/accept/', methods=['POST'])
@auth.login_required
def challenge_accept(challenge_id):
  challenge_db = _my_incoming(challenge_id)
  if challenge_db:
    challenges.answer(challenge_db, True)
    club_notify.queue_challenge(challenge_db)
    flask.flash(_('Τέλεια! Κανονίστε μέρα και γήπεδο.'), category='success')
  return _back()


@app.route('/challenges/<int:challenge_id>/decline/', methods=['POST'])
@auth.login_required
def challenge_decline(challenge_id):
  reason = flask.request.form.get('reason')
  if reason not in challenges.REASON_KEYS:
    flask.abort(400)
  challenge_db = _my_incoming(challenge_id)
  if challenge_db:
    challenges.answer(challenge_db, False, reason)
    club_notify.queue_challenge(challenge_db)
    flask.flash(_('Εντάξει, την επόμενη φορά.'), category='success')
  return _back()


@app.route('/challenges/<int:challenge_id>/delete/', methods=['POST'])
@auth.admin_required
def challenge_delete(challenge_id):
  """Admin only: delete a challenge silently, with no email or phone
  notification to either player. It leaves no trace, like an expired one."""
  if not ChallengeForm().validate_on_submit():
    flask.abort(400)
  challenge_db = model.Challenge.get_by_id(challenge_id)
  if challenge_db:
    challenge_db.key.delete()
    flask.flash(_('Η πρόκληση σβήστηκε.'), category='success')
  else:
    flask.flash(_('Αυτή η πρόκληση δεν υπάρχει πια.'), category='warning')
  return _back()
