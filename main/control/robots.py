"""What search engines are told: /robots.txt, and the sitemap with all that they may find.
Nothing on the site links to some of it: the tributes, and the page of a member for as long
as it is public (Lipis, 2026-12-28)."""

import flask

import academy_friends
import academy_store
import config
import metrisis
import model
import mountains
import util

from main import app
from .academy_house import ROOMS
from .chess_profile import chess_url
from .chess_profile import roster
from .hidden_page import tributes
from .secret_page import search_urls


@app.route('/robots.txt')
def robots():
  response = flask.make_response(flask.render_template('robots.txt', root=util.site_root()))
  response.headers['Content-Type'] = 'text/plain; charset=utf-8'
  return response


@app.route('/sitemap.xml')
def sitemap():
  player_dbs = model.User.by_rank()
  more = [flask.url_for('athletes'), flask.url_for('club_flow'), flask.url_for('off_tour')]
  more += [flask.url_for('mountain', key=key) for key in mountains.MOUNTAINS]
  more += [page.url for page in tributes()] + search_urls()
  more += [chess_url(one.user) for one in roster() if chess_url(one.user)]
  if academy_store.branch():
    more.append(flask.url_for('academy_welcome'))
    more = [flask.url_for(room.endpoint) for room in ROOMS] + more
    if academy_friends.by_id(metrisis.ID):
      more.append(flask.url_for('academy_metrisis'))
    more.append(flask.url_for('academy_malaga'))
  response = flask.make_response(
    flask.render_template(
      'sitemap.xml',
      root=util.site_root(),
      lastmod=config.CURRENT_VERSION_DATE.strftime('%Y-%m-%d'),
      player_dbs=[p for p in player_dbs if p.elo > 0 and p.active],
      more=more,
    )
  )
  response.headers['Content-Type'] = 'application/xml'
  return response
