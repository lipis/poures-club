# coding: utf-8
"""The Poures logo and app icons on every page. The files in static/img are
cached long, so every link carries the deploy version and phones fetch the
new one after a deploy."""

import config

from main import app

STATIC = {
  ('logo', 'svg'): '/p/img/logo.svg',
  ('logo', 192): '/p/img/logo-192.png',
  ('logo', 512): '/p/img/logo-512.png',
  ('icon', 180): '/p/img/apple-touch-icon.png',
  ('icon', 192): '/p/img/icon-192.png',
  ('icon', 512): '/p/img/icon-512.png',
}


def logo_url(kind='logo', size='svg'):
  """URL of the logo ('logo') or app icon ('icon') at a size, with the version."""
  return '%s?%s' % (STATIC[(kind, size)], config.CURRENT_VERSION_ID)


app.jinja_env.globals['logo_url'] = logo_url
