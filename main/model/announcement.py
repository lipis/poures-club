# coding: utf-8

from __future__ import absolute_import

from datetime import date

from google.appengine.ext import ndb

import announce
import model


class Announcement(model.Base):
  """A banner on top of the site: Greek and English text, a look, an audience
  and the days it runs. Rules in announce.py, pages in control/announcement.py."""
  text_el = ndb.TextProperty(default='', verbose_name='Greek text')
  text_en = ndb.TextProperty(default='', verbose_name='English text')
  style = ndb.StringProperty(default='news', choices=announce.STYLE_KEYS, verbose_name='Look')
  audience = ndb.StringProperty(default='all', verbose_name='Who sees it')
  place = ndb.StringProperty(default='all', choices=announce.PLACE_KEYS, verbose_name='Where')
  starts = ndb.DateProperty(verbose_name='From')
  ends = ndb.DateProperty(verbose_name='Until')
  active = ndb.BooleanProperty(default=True, verbose_name='On')
  dismissible = ndb.BooleanProperty(default=True, verbose_name='Members can close it')

  def text(self, lang):
    """English falls back to Greek, like the rest of the site."""
    return (self.text_en if lang == 'en' and self.text_en else self.text_el) or ''

  def html(self, lang):
    return announce.render(self.text(lang))

  def status(self, today):
    return announce.status(self.active, self.starts, self.ends, today)

  @property
  def status_today(self):
    return self.status(date.today())

  @property
  def icon(self):
    return announce.ICONS.get(self.style, 'megaphone')

  @property
  def audience_name(self):
    return dict(announce.AUDIENCES).get(self.audience, self.audience)

  @property
  def place_name(self):
    return dict(announce.PLACES).get(self.place, self.place)

  @property
  def seen_key(self):
    """Changes when the announcement is edited, so a closed one shows again."""
    stamp = int(self.modified.timestamp()) if self.modified else 0
    return '%s-%d' % (self.key.id() if self.key else 'new', stamp)
