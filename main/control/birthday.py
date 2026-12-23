"""Everyone's birthdays: /birthdays/, for signed-in members only (birthdays.py)."""

import flask

import auth
import birthdays
import model
import slam_store
import summits

from main import app


@app.route('/birthdays/')
@auth.login_required
def birthday_list():
  today = slam_store.today()
  user_dbs = model.User.query(model.User.active == True).fetch()  # noqa: E712
  coming = birthdays.upcoming(user_dbs, today, days=366, most=None)
  return flask.render_template(
    'birthdays.html',
    html_class='birthdays-page',
    title='Τα γενέθλιά μας',
    month_names=summits.MONTHS,
    months=birthdays.by_month(user_dbs, today),
    # Whoever shares the next day with a birthday.
    next_rows=[row for row in coming if row[0] == coming[0][0]],
    viewer_db=auth.current_user_db(),
    today=today,
  )
