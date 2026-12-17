# coding: utf-8

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import config
import model
import util

from main import app


###############################################################################
# Admin List
###############################################################################
@app.route('/admin/elo/')
@auth.admin_required
def admin_elo_list():
  elo_dbs, elo_cursor = model.Elo.get_dbs(
    order=util.param('order') or '-modified',
  )
  return flask.render_template(
    'elo/admin_elo_list.html',
    html_class='admin-elo-list',
    title='Elo List',
    elo_dbs=elo_dbs,
    next_url=util.generate_next_url(elo_cursor),
    api_url=flask.url_for('api.admin.elo.list'),
  )


###############################################################################
# Admin Update
###############################################################################

class EloUpdateAdminForm(flask_wtf.FlaskForm):
  day_key = wtforms.SelectField(
    model.Elo.day_key._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[],
  )
  user_key = wtforms.SelectField(
    model.Elo.user_key._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[],
  )
  elo = wtforms.FloatField(
    model.Elo.elo._verbose_name,
    [wtforms.validators.DataRequired()],
  )
  elo_diff = wtforms.FloatField(
    model.Elo.elo_diff._verbose_name,
    [wtforms.validators.Optional()],
  )


@app.route('/admin/elo/create/', methods=['GET', 'POST'])
@app.route('/admin/elo/<int:elo_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_elo_update(elo_id=0):
  if elo_id:
    elo_db = model.Elo.get_by_id(elo_id)
  else:
    elo_db = model.Elo()

  if not elo_db:
    flask.abort(404)

  form = EloUpdateAdminForm(obj=elo_db)

  day_dbs, day_cursor = model.Day.get_dbs(limit=-1)
  user_dbs, user_cursor = model.User.get_dbs(limit=-1)
  form.day_key.choices = [(c.key.urlsafe().decode(), c.key.id()) for c in day_dbs]
  form.user_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.day_key.data = elo_db.day_key.urlsafe().decode() if elo_db.day_key else None
    form.user_key.data = elo_db.user_key.urlsafe().decode() if elo_db.user_key else None

  if form.validate_on_submit():
    form.day_key.data = ndb.Key(urlsafe=form.day_key.data) if form.day_key.data else None
    form.user_key.data = ndb.Key(urlsafe=form.user_key.data) if form.user_key.data else None
    form.populate_obj(elo_db)
    elo_db.put()
    return flask.redirect(flask.url_for('admin_elo_list', order='-modified'))

  return flask.render_template(
    'elo/admin_elo_update.html',
    title='%s' % '%sElo' % ('' if elo_id else 'New '),
    html_class='admin-elo-update',
    form=form,
    elo_db=elo_db,
    back_url_for='admin_elo_list',
    api_url=flask.url_for('api.admin.elo', elo_key=elo_db.key.urlsafe().decode() if elo_db.key else ''),
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/admin/elo/<int:elo_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_elo_delete(elo_id):
  elo_db = model.Elo.get_by_id(elo_id)
  elo_db.key.delete()
  flask.flash('Elo deleted.', category='success')
  return flask.redirect(flask.url_for('admin_elo_list'))
