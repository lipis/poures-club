import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import jinja2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'main'))

import ready_made


def the_script():
  """bin/ready.py, which the deploy runs."""
  spec = importlib.util.spec_from_file_location(
    'ready', os.path.join(HERE, '..', 'bin', 'ready.py')
  )
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  return module


class ReadyMadeTest(unittest.TestCase):
  def setUp(self):
    self.here = tempfile.mkdtemp()
    self.addCleanup(shutil.rmtree, self.here)
    self.pages = {'home.html': 'Hi {{name}}. {% include "bit/ball.html" %}', 'bit/ball.html': 'Out'}

  def a_server(self):
    """A new one, that has made nothing. It says what it makes by itself."""
    env = jinja2.Environment(
      loader=jinja2.DictLoader(self.pages), bytecode_cache=ready_made.ReadyMade(self.here)
    )
    env.made = []
    make = env.compile

    def compile(source, name=None, *args, **kwargs):
      env.made.append(name)
      return make(source, name, *args, **kwargs)

    env.compile = compile
    return env

  def home(self, env):
    return env.get_template('home.html').render(name='Alice')

  def test_what_is_ready_is_only_read(self):
    self.assertEqual(ready_made.make(self.a_server(), self.here), 2)
    env = self.a_server()
    self.assertEqual(self.home(env), 'Hi Alice. Out')
    self.assertEqual(env.made, [])

  def test_what_has_changed_since_is_made_on_the_spot(self):
    ready_made.make(self.a_server(), self.here)
    self.pages['bit/ball.html'] = 'In'
    env = self.a_server()
    self.assertEqual(self.home(env), 'Hi Alice. In')
    self.assertEqual(env.made, ['bit/ball.html'])

  def test_with_nothing_ready_all_works_and_nothing_is_saved(self):
    for here in (self.here, os.path.join(self.here, 'nowhere')):
      self.here = here
      env = self.a_server()
      self.assertEqual(self.home(env), 'Hi Alice. Out')
      self.assertEqual(env.made, ['home.html', 'bit/ball.html'])
    self.assertEqual(os.listdir(os.path.dirname(self.here)), [])

  def test_all_of_them_are_made_from_the_beginning_every_time(self):
    """A filter that wants to know the page too is called in another way, so a template that
    has it has to be made again, though nothing in it has changed."""
    self.pages = {'score.html': '{{6|games}}', 'old.html': ''}
    env = self.a_server()
    env.filters['games'] = lambda games: '%d games' % games
    ready_made.make(env, self.here)
    del self.pages['old.html']
    env = self.a_server()
    env.filters['games'] = jinja2.pass_context(lambda page, games: '%s: %d' % (page['set'], games))
    self.assertEqual(ready_made.make(env, self.here), 1)
    self.assertEqual(len(os.listdir(self.here)), 1)  # nothing is left of the old one
    self.assertEqual(env.get_template('score.html').render(set='First'), 'First: 6')
    self.assertEqual(env.made, ['score.html'])

  def test_what_another_python_made_is_left_alone(self):
    with mock.patch.object(ready_made, 'NAMES', '%s.another'):
      ready_made.make(self.a_server(), self.here)
    env = self.a_server()
    self.assertEqual(self.home(env), 'Hi Alice. Out')
    self.assertEqual(len(env.made), 2)

  def test_the_server_that_makes_them_stays_as_it_was(self):
    env = self.a_server()
    theirs = env.bytecode_cache
    ready_made.make(env, self.here)
    self.assertIs(env.bytecode_cache, theirs)

  def test_the_code_is_good_whatever_its_date(self):
    """The upload gives every file another date, and Python doesn't trust what it made of a
    file with another date, unless it was told to look at what is in it."""
    path = os.path.join(self.here, 'ball.py')
    with open(path, 'w') as file:
      file.write('IS_OUT = True\n')
    self.assertTrue(the_script().code(self.here))
    with open(importlib.util.cache_from_source(path), 'rb') as file:
      made = file.read(16)
    self.assertEqual(made[:4], importlib.util.MAGIC_NUMBER)
    self.assertEqual(int.from_bytes(made[4:8], 'little'), 0b11)
    self.assertEqual(made[8:], importlib.util.source_hash(b'IS_OUT = True\n'))


if __name__ == '__main__':
  unittest.main()
