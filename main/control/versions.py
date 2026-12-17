# coding: utf-8

from importlib import metadata


DISTRIBUTIONS = [
  'appengine-python-standard',
  'authlib',
  'blinker',
  'flask',
  'flask-login',
  'flask-restful',
  'flask-wtf',
  'gunicorn',
  'itsdangerous',
  'jinja2',
  'requests',
  'unidecode',
  'werkzeug',
  'wtforms',
]


def get_version(name):
  try:
    return metadata.version(name)
  except metadata.PackageNotFoundError:
    return 'not installed'


def get_versions(working_set=True):
  versions = [(name, get_version(name)) for name in DISTRIBUTIONS]
  if working_set:
    for dist in metadata.distributions():
      versions.append(('{} *'.format(dist.metadata['Name']), dist.version))
  versions.sort()
  return versions
