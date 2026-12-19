# coding: utf-8

from __future__ import absolute_import

import datetime

from google.appengine.ext import ndb

from api import fields
import config
import model
import util

# Summer 2002; no exact day is known.
FOUNDED = datetime.date(2002, 7, 1)


class Config(model.Base, model.ConfigAuth):
  analytics_id = ndb.StringProperty(default='', verbose_name='Tracking ID')
  # Old raw-HTML announcement; moved to an Announcement once (control/announcement.py).
  announcement_html = ndb.TextProperty(default='', verbose_name='Announcement HTML')
  announcement_type = ndb.StringProperty(default='info', choices=['info', 'warning', 'success', 'danger'])
  anonymous_recaptcha = ndb.BooleanProperty(default=False, verbose_name='Use reCAPTCHA in forms for unauthorized users')
  brand_name = ndb.StringProperty(default=config.APPLICATION_ID)
  check_unique_email = ndb.BooleanProperty(default=True, verbose_name='Check for uniqueness of the verified emails')
  email_authentication = ndb.BooleanProperty(default=False, verbose_name='Email authentication for sign in/sign up')
  feedback_email = ndb.StringProperty(default='')
  # Random on the first run, so every install has its own and none is in git.
  flask_secret_key = ndb.StringProperty(default=util.uuid())
  notify_on_new_user = ndb.BooleanProperty(default=True, verbose_name='Send an email notification when a user signs up')
  recaptcha_private_key = ndb.StringProperty(default='', verbose_name='Private Key')
  recaptcha_public_key = ndb.StringProperty(default='', verbose_name='Public Key')
  salt = ndb.StringProperty(default=util.uuid())
  trusted_hosts = ndb.StringProperty(repeated=True, verbose_name='Trusted Hosts')
  verify_email = ndb.BooleanProperty(default=True, verbose_name='Verify user emails')
  k = ndb.IntegerProperty(default=30, verbose_name='Constant K for Elo rating')
  elo = ndb.IntegerProperty(default=1500, verbose_name='Starting Elo rating')
  days = ndb.IntegerProperty(default=60, verbose_name='Days active')
  edit_days = ndb.IntegerProperty(default=3, verbose_name='Days players can fix their matches')
  # One-time Elo recalibration (Admin > Actions)
  elo_recalculate_started = ndb.DateTimeProperty(verbose_name='Elo recalibration started')
  elo_recalculate_done = ndb.DateTimeProperty(verbose_name='Elo recalibration done')
  # One-time move from the old 'player' permission to the Tennis club (migrate.py)
  tennis_from_player_done = ndb.BooleanProperty(default=False)
  # Last time the ranking was recalculated (daily cron or Admin > Run now)
  rank_calculated = ndb.DateTimeProperty(verbose_name='Ranking calculated')
  # Members whose email is here get the Founder tag when they sign in.
  # Private: kept out of FIELDS (and the public repo).
  founder_emails = ndb.StringProperty(repeated=True, verbose_name='Founder emails')
  # Poures started at Dec, Navarinou, Thessaloniki during the Warcraft III
  # launch, summer 2002. No exact day is known; the year is what the site
  # shows ("since 2002") and the date counts the founders' years.
  founded = ndb.DateProperty(default=FOUNDED, verbose_name='Founding date')
  # The club's main activity: a key from clubs.CLUBS. It leads every list of
  # clubs. Tennis until further notice (Lipis, 2026-12-19).
  main_club = ndb.StringProperty(default='tennis', verbose_name='Main activity')
  # The club's own logo (model.ClubLogo); empty keeps the Poures logo.
  logo_version = ndb.StringProperty(default='', verbose_name='Logo')

  @property
  def elo_recalculate_status(self):
    if not self.elo_recalculate_started:
      return 'pending'
    if self.elo_recalculate_done and self.elo_recalculate_done >= self.elo_recalculate_started:
      return 'done'
    return 'running'

  @property
  def founded_year(self):
    return (self.founded or FOUNDED).year

  def founded_years(self, today):
    """Full years since the founding date."""
    founded = self.founded or FOUNDED
    return today.year - founded.year - ((today.month, today.day) < (founded.month, founded.day))

  @property
  def has_anonymous_recaptcha(self):
    return bool(self.anonymous_recaptcha and self.has_recaptcha)

  @property
  def has_email_authentication(self):
    return bool(self.email_authentication and self.feedback_email and self.verify_email)

  @property
  def has_recaptcha(self):
    return bool(self.recaptcha_private_key and self.recaptcha_public_key)

  # A single Config entity with the id 'master', as in every gae-init app.
  @classmethod
  def get_master_db(cls):
    return cls.get_or_insert('master')

  FIELDS = {
    'analytics_id': fields.String,
    'announcement_html': fields.String,
    'announcement_type': fields.String,
    'anonymous_recaptcha': fields.Boolean,
    'brand_name': fields.String,
    'check_unique_email': fields.Boolean,
    'email_authentication': fields.Boolean,
    'feedback_email': fields.String,
    'flask_secret_key': fields.String,
    'notify_on_new_user': fields.Boolean,
    'recaptcha_private_key': fields.String,
    'recaptcha_public_key': fields.String,
    'salt': fields.String,
    'trusted_hosts': fields.List(fields.String),
    'verify_email': fields.Boolean,
  }

  FIELDS.update(model.Base.FIELDS)
  FIELDS.update(model.ConfigAuth.FIELDS)
