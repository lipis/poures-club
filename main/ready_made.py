"""The templates, made before they get to the server.

The first time that somebody needs a template, Jinja turns it into Python. A page has about
forty of them, and each takes the server a tenth of a second: whoever came first after a
deploy, or after an hour without visitors, looked at nothing for some seconds. The deploy
makes them all now (bin/ready.py), and here they are only read. One that isn't there, or has
changed since, is made on the spot, as it is on your computer."""

import importlib.util
import os
import shutil

import jinja2

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ready')
# What is made is good only for the Python that made it, so the names say which one that was.
NAMES = '%s.' + importlib.util.MAGIC_NUMBER.hex()


class ReadyMade(jinja2.BytecodeCache):
  """What Jinja asks before it makes a template. It looks by itself whether the template is
  still the same."""

  def __init__(self, here=HERE):
    self.here = here

  def get_cache_key(self, name, filename=None):
    """By its name alone: on the server the site is in another folder."""
    return name

  def path(self, bucket):
    return os.path.join(self.here, NAMES % bucket.key)

  def load_bytecode(self, bucket):
    try:
      with open(self.path(bucket), 'rb') as file:
        bucket.load_bytecode(file)
    except OSError:
      pass

  def dump_bytecode(self, bucket):
    """Nothing can be saved next to the code there."""


class Maker(ReadyMade):
  """Only writes. What was made before may be of another day: a template can be the same and
  a filter in it not."""

  def load_bytecode(self, bucket):
    pass

  def dump_bytecode(self, bucket):
    os.makedirs(os.path.dirname(self.path(bucket)), exist_ok=True)
    with open(self.path(bucket), 'wb') as file:
      bucket.write_bytecode(file)


def make(env, here=HERE):
  """Makes all of them from the beginning, and says how many they are."""
  shutil.rmtree(here, ignore_errors=True)
  maker = env.overlay(bytecode_cache=Maker(here), cache_size=0)
  names = maker.list_templates()
  for name in names:
    maker.get_template(name)
  return len(names)
