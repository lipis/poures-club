from google.appengine.ext import ndb

import model
import util


class Config(model.Base, model.ConfigAuth):
  # Signs the sign-in cookies. Random on the first run, so every install has
  # its own and none is in git. Private: kept out of FIELDS; changing it signs
  # everyone out.
  flask_secret_key = ndb.StringProperty(default=util.uuid())
  # One-time Elo recalibration (Admin > Actions)
  elo_recalculate_started = ndb.DateTimeProperty(verbose_name='Elo recalibration started')
  elo_recalculate_done = ndb.DateTimeProperty(verbose_name='Elo recalibration done')
  # One-time move from the old 'player' permission to the Tennis club (migrate.py)
  tennis_from_player_done = ndb.BooleanProperty(default=False)
  # The last rewrite of the saved phones as +306941234567 (migrate.PHONES)
  phones_edition = ndb.IntegerProperty(default=0)
  # One-time search for the member of a page that had its file already (migrate.py)
  band_given = ndb.BooleanProperty(default=False, indexed=False)
  # One-time look at chess.com for the flags of whoever is in the chess club (migrate.py)
  chess_flags_done = ndb.BooleanProperty(default=False, indexed=False)
  # One-time look at everybody's username, for the address of their page (migrate.py)
  one_username_done = ndb.BooleanProperty(default=False, indexed=False)
  # One-time move of the ideas for the rules to the support (migrate.py)
  rule_ideas_done = ndb.BooleanProperty(default=False, indexed=False)
  # One-time opening of the position at the support (migrate.py)
  support_job_done = ndb.BooleanProperty(default=False, indexed=False)
  # The personal pages that a deploy has made public for their member (migrate.SAID_YES)
  said_yes = ndb.StringProperty(repeated=True, indexed=False)
  # Until when in a live match the till of Stoixismash is open: one of stakes.UNTIL. Its owner
  # says so in their control room (control/smash_office.py).
  smash_until = ndb.StringProperty(default='set', indexed=False)
  # The branches that look for somebody to run them, by key (hiring.py).
  jobs = ndb.StringProperty(repeated=True, indexed=False)
  # The pub of the Bulldogs, its name and its street, as whoever runs that club has typed it
  # (bulldogs.pub). It is for the members, so it is in here and not in the code.
  bulldogs_pub = ndb.StringProperty(default='', indexed=False)
  # Their own drink there, what it's called and what's in it (bulldogs.drink). It has the name of
  # one of us in it, so it's in here too.
  bulldogs_drink = ndb.StringProperty(default='', indexed=False)
  bulldogs_recipe = ndb.TextProperty(default='')
  # And the food next door (bulldogs.menu): the name over its door, what they cook and the day
  # that it was like that.
  bulldogs_food = ndb.StringProperty(default='', indexed=False)
  bulldogs_menu = ndb.TextProperty(default='')
  bulldogs_menu_day = ndb.DateProperty(indexed=False)
  # And the poster that hangs at the top of their page (bulldogs.hang): {'version', 'width',
  # 'height'}, or nothing. Its picture is a BulldogsPoster.
  bulldogs_poster = ndb.JsonProperty(default={})
  # Last time the ranking was recalculated (daily cron or Admin > Run now)
  rank_calculated = ndb.DateTimeProperty(verbose_name='Ranking calculated')
  # Phone notifications (push.py): the club's own VAPID key pair, made on the
  # first use so nothing has to be set up and none is in git. Private: kept
  # out of FIELDS.
  push_public_key = ndb.StringProperty(default='', indexed=False)
  push_private_key = ndb.StringProperty(default='', indexed=False)

  @property
  def elo_recalculate_status(self):
    if not self.elo_recalculate_started:
      return 'pending'
    if self.elo_recalculate_done and self.elo_recalculate_done >= self.elo_recalculate_started:
      return 'done'
    return 'running'

  # A single Config entity with the id 'master', as in every gae-init app.
  @classmethod
  def get_master_db(cls):
    return cls.get_or_insert('master')

  FIELDS = dict(model.Base.FIELDS)
  FIELDS.update(model.ConfigAuth.FIELDS)
