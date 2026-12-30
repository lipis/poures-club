import datetime
from urllib.parse import urlencode
from uuid import uuid4
import re
import unicodedata

from google.appengine.datastore.datastore_query import Cursor
from google.appengine.ext import ndb
import flask
import phonenumbers
from unidecode import unidecode
import wtforms

import config
import rating


###############################################################################
# Request Parameters
###############################################################################
_TRUE_VALUES = ('true', '1', 'yes', 'on', 'y', 't')
_FALSE_VALUES = ('false', '0', 'no', 'off', 'n', 'f')


def _request_value(name):
  """A request argument from the query string, the form or a JSON body."""
  request = flask.request
  if name in request.args:
    return request.args.get(name)
  if name in request.form:
    return request.form.get(name)
  json_body = request.get_json(silent=True) if request.is_json else None
  if isinstance(json_body, dict):
    return json_body.get(name)
  return None


def param(name, cast=None):
  value = _request_value(name)
  if cast is list:
    if value is None or value == '':
      return []
    if isinstance(value, list):
      return [str(v) for v in value]
    return [v for v in str(value).split(',')]
  if value is None:
    return None
  if cast is None or cast is ndb.Key:
    value = str(value)
    return ndb.Key(urlsafe=value) if cast is ndb.Key and value else value
  if cast is bool:
    if isinstance(value, bool):
      return value
    value = str(value).strip().lower()
    if value in _TRUE_VALUES:
      return True
    if value in _FALSE_VALUES:
      return False
    flask.abort(422)
  try:
    return cast(value)
  except TypeError, ValueError:
    flask.abort(422)


def is_trusted_url(next_url):
  if not next_url:
    return ''
  if next_url.startswith('/') and not next_url.startswith(('//', '/\\')):
    # A path on this site (next=request.path): make it a full URL.
    next_url = flask.request.host_url.rstrip('/') + next_url
  if not next_url.startswith(flask.request.host_url):
    return flask.url_for('welcome')
  return next_url


def get_next_url(next_url=''):
  next_url = next_url or param('next') or param('next_url')
  if next_url:
    do_not_redirect_urls = [flask.url_for('signin')]
    if any(url in next_url for url in do_not_redirect_urls):
      return flask.url_for('welcome')
    return is_trusted_url(next_url)
  return is_trusted_url(flask.request.referrer)


def site_root():
  """What goes in front of a path in an address that leaves the site."""
  if config.PRODUCTION:
    return config.CANONICAL_ROOT
  return flask.request.url_root.rstrip('/')


###############################################################################
# Model manipulations
###############################################################################
def get_dbs(
  query, order=None, limit=None, cursor=None, prev_cursor=False, keys_only=None, **filters
):
  # ndb cursors only go forward: the previous page is the same query in reverse.
  model_class = ndb.Model._kind_map[query.kind]
  query_prev = query
  if order:
    for o in order.split(','):
      if o.startswith('-'):
        query = query.order(-model_class._properties[o[1:]])
        if prev_cursor:
          query_prev = query_prev.order(model_class._properties[o[1:]])
      else:
        query = query.order(model_class._properties[o])
        if prev_cursor:
          query_prev = query_prev.order(-model_class._properties[o])

  for prop, value in filters.items():
    if value is None:
      continue
    for val in value if isinstance(value, list) else [value]:
      query = query.filter(model_class._properties[prop] == val)
      if prev_cursor:
        query_prev = query_prev.filter(model_class._properties[prop] == val)

  limit = limit or config.DEFAULT_DB_LIMIT
  if limit == -1:
    return list(query.fetch(keys_only=keys_only)), {'next': None, 'prev': None}

  cursor = Cursor.from_websafe_string(cursor) if cursor else None
  model_dbs, next_cursor, more = query.fetch_page(
    limit,
    start_cursor=cursor,
    keys_only=keys_only,
  )
  next_cursor = next_cursor.to_websafe_string().decode() if more else None
  if not prev_cursor:
    return list(model_dbs), {'next': next_cursor, 'prev': None}
  model_dbs_prev, prev_cursor, prev_more = query_prev.fetch_page(
    limit, start_cursor=cursor.reversed() if cursor else None, keys_only=True
  )
  prev_cursor = (
    prev_cursor.reversed().to_websafe_string().decode() if prev_cursor and cursor else None
  )
  return list(model_dbs), {'next': next_cursor, 'prev': prev_cursor}


def get_keys(*arg, **kwargs):
  return get_dbs(*arg, keys_only=True, **kwargs)


###############################################################################
# JSON Response Helpers
###############################################################################
# JSONP (?callback=), from the days before CORS when sites read each other's
# JSON through a <script> tag.
def jsonpify(*args, **kwargs):
  callback = param('callback')
  if callback:
    content = '%s(%s)' % (
      callback,
      flask.jsonify(*args, **kwargs).data,
    )
    mimetype = 'application/javascript'
    return flask.current_app.response_class(content, mimetype=mimetype)
  return flask.jsonify(*args, **kwargs)


###############################################################################
# Helpers
###############################################################################
def flash_undo(text, label, url, category='success'):
  """Says what was just deleted, next to the one tap that brings it back: a
  button that posts to `url` (macro/notice.html)."""
  flask.flash({'text': text, 'label': label, 'url': url}, category=category)


def names_of(user_dbs):
  """'Alice, Bob': these members in a sentence."""
  return ', '.join(db.nickname or db.name for db in user_dbs)


def is_iterable(value):
  return isinstance(value, (tuple, list))


def check_form_fields(*fields):
  fields_data = []
  for field in fields:
    if is_iterable(field):
      fields_data.extend([field.data for field in field])
    else:
      fields_data.append(field.data)
  return all(fields_data)


def generate_next_url(next_cursor, base_url=None, cursor_name='cursor'):
  if isinstance(next_cursor, dict):
    next_cursor = next_cursor.get('next')
  if not next_cursor:
    return None
  base_url = base_url or flask.request.base_url
  args = flask.request.args.to_dict()
  args[cursor_name] = next_cursor
  return '%s?%s' % (base_url, urlencode(args))


def uuid():
  return uuid4().hex


_slugify_strip_re = re.compile(r'[^\w\s-]')
_slugify_hyphenate_re = re.compile(r'[-\s]+')


def slugify(text):
  if not isinstance(text, str):
    text = str(text)
  text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
  text = str(_slugify_strip_re.sub('', text).strip().lower())
  return _slugify_hyphenate_re.sub('-', text)


def to_username(text):
  """'Νίκος Π.' -> 'nikos.p': in Latin letters, with dots between the words."""
  return re.sub(r'[\W_]+', '.', unidecode(text.lower())).strip('.')


def create_name_from_email(email):
  return re.sub(r'_+|-+|\.+|\++', ' ', email.split('@')[0]).title()


def update_query_argument(name, value=None, ignore='cursor', is_list=False):
  ignore = ignore.split(',') if isinstance(ignore, str) else ignore or []
  arguments = {}
  for key, val in flask.request.args.items():
    if key not in ignore and (is_list and value is not None or key != name):
      arguments[key] = val
  if value is not None:
    if is_list:
      values = []
      if name in arguments:
        values = arguments[name].split(',')
        del arguments[name]
      if value in values:
        values.remove(value)
      else:
        values.append(value)
      if values:
        arguments[name] = ','.join(values)
    else:
      arguments[name] = value
  query = '&'.join('%s=%s' % item for item in sorted(arguments.items()))
  return '%s%s' % (flask.request.path, '?%s' % query if query else '')


def parse_tags(tags, separator=None):
  if not is_iterable(tags):
    tags = str(tags.strip()).split(separator or config.TAG_SEPARATOR)
  return [tag for tag in sorted(set(tags)) if tag]


###############################################################################
# Lambdas
###############################################################################
strip_filter = lambda x: x.strip() if x else ''
email_filter = lambda x: x.lower().strip() if x else ''


sort_filter = lambda x: sorted(x) if x else []


def is_valid_birthday(day):
  """A birthday in the past, at most 110 years ago."""
  import slam_store

  today = slam_store.today()
  return datetime.date(today.year - 110, 1, 1) <= day <= today


_chess_re = re.compile(r'^[A-Za-z0-9_-]{3,25}$')
_chess_url_re = re.compile(
  r'^(?:https?://)?(?:www\.)?chess\.com/(?:member|players?)/([^/?#]+)', re.I
)


def chess_filter(value):
  """A chess.com username from what a member typed: the name, @name or a
  link to their profile."""
  value = (value or '').strip()
  match = _chess_url_re.match(value)
  if match:
    value = match.group(1)
  return value.lstrip('@').strip()


def is_valid_chess(username):
  return bool(_chess_re.match(username or ''))


PHONE_REGION = 'GR'


def _parse_phone(phone):
  """The number in what somebody typed, None if there is none. Without a
  country code it's Greek, also when the + or the 0 in front is a slip
  (+694…, 0694…, +30 0694…); one that can't be Greek may only be missing its
  + (447400123456). A number has to be a real one in its country; of a
  foreign one with its code the length is enough."""
  phone = (phone or '').replace('(0)', '').strip()
  has_code = phone.startswith(('+', '00'))
  is_real = phonenumbers.is_valid_number
  tries = [(phone, is_real)]
  digits = re.sub(r'[\s+().-]', '', phone)
  if greek := re.fullmatch(r'(?:0*30)*0*([1-9]\d{9})', digits, re.ASCII):
    tries.append(('+30' + greek.group(1), is_real))
  if has_code:
    tries.append((phone, lambda n: n.country_code != 30 and phonenumbers.is_possible_number(n)))
  else:
    tries.append(('+' + phone, is_real))
  for text, is_right in tries:
    try:
      number = phonenumbers.parse(text, PHONE_REGION)
    except phonenumbers.NumberParseException:
      continue
    if is_right(number):
      return number
  return None


def phone_filter(phone):
  """How every phone is saved and shown: +306941234567, with the country code
  and no spaces (Lipis, 2026-12-27), however it was typed. What isn't a phone
  stays as it is, for is_valid_phone to turn down."""
  number = _parse_phone(phone)
  if not number:
    return (phone or '').strip()
  return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def is_valid_phone(phone):
  return bool(_parse_phone(phone))


def phone_digits(phone):
  """(30, '6941234567'): the code of the country, and the rest of it. None for a bad number."""
  number = _parse_phone(phone)
  return number and (number.country_code, phonenumbers.national_significant_number(number))


def phone_validator(message):
  """For a form's phone field, after phone_filter."""

  def validate(form, field):
    if not is_valid_phone(field.data):
      raise wtforms.ValidationError(message)

  return validate


def whatsapp_url(phone):
  """https://wa.me/<country code and number>, or '' for a bad number."""
  if not is_valid_phone(phone):
    return ''
  return 'https://wa.me/%s' % phone_filter(phone).lstrip('+')


def whatsapp_call_url(phone):
  """The same, but it calls instead of opening the chat. WhatsApp knows it on a
  phone or a tablet, not on a computer."""
  return whatsapp_url(phone).replace('wa.me/', 'wa.me/call/')


###############################################################################
# Elo stuff - https://www.geeksforgeeks.org/elo-rating-algorithm/
###############################################################################
def elo_probability(rating1, rating2):
  return rating.probability(rating1, rating2)


def elo_diff(rating_1, rating_2, result):
  return rating.set_diff(rating_1, rating_2, result, config.K_FACTOR)
