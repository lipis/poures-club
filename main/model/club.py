# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

import model


class Club(model.Base):
  """A club the admin started in Admin > Clubs. The id is the club key that
  members carry on User.clubs, so it never changes. The built-in clubs live
  in clubs.py; control/club_start.py plugs these in next to them."""
  name_el = ndb.StringProperty(required=True, verbose_name='Greek name')
  name_en = ndb.StringProperty(default='', verbose_name='English name')
  about_el = ndb.TextProperty(default='', verbose_name='What it is (Greek)')
  about_en = ndb.TextProperty(default='', verbose_name='What it is (English)')
  icon = ndb.StringProperty(default='bi-trophy', verbose_name='Icon')
  # Who came up with the club's name: they get their own welcome email.
  named_by = ndb.KeyProperty(kind='User', verbose_name='Came up with the name')
  started_by = ndb.KeyProperty(kind='User')
  # The welcome email to the founders: when it went and to how many.
  welcomed = ndb.DateTimeProperty()
  welcomed_count = ndb.IntegerProperty(default=0)

  @property
  def key_name(self):
    return self.key.id() if self.key else ''

  def name(self, lang):
    return (self.name_en if lang == 'en' and self.name_en else self.name_el) or ''

  def about(self, lang):
    return (self.about_en if lang == 'en' and self.about_en else self.about_el) or ''
