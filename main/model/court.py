# coding: utf-8

from __future__ import absolute_import

import re
from urllib.parse import quote

from google.appengine.ext import ndb

from api import fields
import model
import util


SURFACES = ('clay', 'hard', 'grass')

# Coordinates inside a Google Maps link, most precise first: the place pin
# (!3d<lat>!4d<lng>), then ?q=/ll=/destination=<lat>,<lng>, then the map
# centre (@<lat>,<lng>,<zoom>z).
_COORD = r'(-?\d{1,2}\.\d+)'
_LINK_PATTERNS = [
  re.compile(r'!3d' + _COORD + r'!4d' + r'(-?\d{1,3}\.\d+)'),
  re.compile(r'[?&](?:q|ll|query|destination|daddr)=' + _COORD + r'(?:,|%2C)\s*(-?\d{1,3}\.\d+)', re.I),
  re.compile(r'@' + _COORD + r',(-?\d{1,3}\.\d+)'),
]


def parse_location(text):
  """'40.6, 22.9', a Google Maps link with coordinates, or None."""
  text = (text or '').strip()
  if not text:
    return None
  match = re.fullmatch(r'\s*(-?\d{1,2}(?:\.\d+)?)\s*[, ]\s*(-?\d{1,3}(?:\.\d+)?)\s*', text)
  matches = [match] if match else [p.search(text) for p in _LINK_PATTERNS]
  for match in matches:
    if match:
      lat, lng = float(match.group(1)), float(match.group(2))
      if -90 <= lat <= 90 and -180 <= lng <= 180:
        return ndb.GeoPt(lat, lng)
  return None


class Court(model.Base):
  name = ndb.StringProperty(required=True, verbose_name=u'Όνομα')
  address = ndb.StringProperty(default='', verbose_name=u'Διεύθυνση')
  phone = ndb.StringProperty(default='', verbose_name=u'Τηλέφωνο')
  google_maps_link = ndb.StringProperty(required=True, verbose_name=u'Σύνδεσμος Google Maps')
  location = ndb.GeoPtProperty(indexed=False, verbose_name=u'Συντεταγμένες')
  booking_url = ndb.StringProperty(default='', indexed=False, verbose_name=u'Σύνδεσμος κράτησης')
  clay = ndb.IntegerProperty(default=0, verbose_name=u'Χώμα')
  grass = ndb.IntegerProperty(default=0, verbose_name=u'Γρασίδι')
  hard = ndb.IntegerProperty(default=0, verbose_name=u'Σκληρό')
  comments = ndb.StringProperty(default='', verbose_name=u'Σχόλια')

  @classmethod
  def get_dbs(cls, order=None, **kwargs):
    return super(Court, cls).get_dbs(
      order=order or util.param('order') or 'name',
      **kwargs
    )

  def _pre_put_hook(self):
    if not self.location:
      self.location = parse_location(self.google_maps_link)

  @property
  def surfaces(self):
    """[('clay', 3), ('hard', 1)]: the surfaces this court has, with counts."""
    return [(s, getattr(self, s)) for s in SURFACES if getattr(self, s)]

  @property
  def only_surface(self):
    """The surface when all the courts here are one kind, for the match form."""
    surfaces = self.surfaces
    return surfaces[0][0] if len(surfaces) == 1 else None

  @property
  def tel(self):
    return re.sub(r'[^\d+]', '', self.phone or '')

  @property
  def _destination(self):
    if self.location:
      return '%s,%s' % (self.location.lat, self.location.lon)
    return quote(', '.join(p for p in [self.name, self.address] if p))

  @property
  def directions_url(self):
    """Google Maps turn-by-turn from where you are (opens the app on phones)."""
    return 'https://www.google.com/maps/dir/?api=1&destination=%s' % self._destination

  @property
  def apple_maps_url(self):
    return 'https://maps.apple.com/?daddr=%s&q=%s' % (self._destination, quote(self.name or ''))

  FIELDS = {
    'name': fields.String,
    'address': fields.String,
    'phone': fields.String,
    'google_maps_link': fields.String,
    'location': fields.GeoPt,
    'booking_url': fields.String,
    'clay': fields.Integer,
    'grass': fields.Integer,
    'hard': fields.Integer,
    'comments': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
