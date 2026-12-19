#!/usr/bin/env python3
# coding: utf-8
"""gae-init's run.py, brought to Python 3.

  python3 run.py -d      create temp/venv and install the Python packages
  python3 run.py -s      start the local server (devserver.py) on :8080
  python3 run.py -t      run the tests
  python3 run.py -c      check that the tools are installed

gulp calls this for you (`yarn install` runs `-d`, `gulp` runs `-s`).
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import venv
from datetime import datetime

__version__ = '7.0.0'  # gae-init 6.2.1 + Python 3 (poures.club)

PYTHON_VERSION = (3, 12)

DIR_ROOT = os.path.dirname(os.path.abspath(__file__))
DIR_MAIN = os.path.join(DIR_ROOT, 'main')
DIR_TEMP = os.path.join(DIR_ROOT, 'temp')
DIR_VENV = os.path.join(DIR_TEMP, 'venv')
DIR_STORAGE = os.path.join(DIR_TEMP, 'storage')
FILE_REQUIREMENTS = os.path.join(DIR_MAIN, 'requirements.txt')
FILE_TEST_REQUIREMENTS = os.path.join(DIR_ROOT, 'test-requirements.txt')
FILE_PIP_GUARD = os.path.join(DIR_TEMP, 'pip.guard')
IS_WINDOWS = platform.system() == 'Windows'
VENV_PYTHON = os.path.join(DIR_VENV, 'Scripts' if IS_WINDOWS else 'bin', 'python')


def print_out(script, filename=''):
  timestamp = datetime.now().strftime('%H:%M:%S')
  if not filename:
    filename = '-' * 46
    script = script.rjust(12, '-')
  print('[%s] %12s %s' % (timestamp, script, filename))


# A guard file's mtime says when pip last ran, so -d is instant when nothing changed.
def guard_is_newer(guard, *watched):
  if not os.path.exists(guard):
    return False
  return all(os.path.getmtime(guard) > os.path.getmtime(w) for w in watched)


def install_dependencies():
  if guard_is_newer(FILE_PIP_GUARD, FILE_REQUIREMENTS, FILE_TEST_REQUIREMENTS) \
      and os.path.exists(VENV_PYTHON):
    return 0
  if sys.version_info[:2] < PYTHON_VERSION:
    print_out('WARNING', 'App Engine runs Python %d.%d; you have %d.%d' % (
      PYTHON_VERSION + sys.version_info[:2]))
  if not os.path.exists(VENV_PYTHON):
    print_out('VENV', DIR_VENV)
    venv.create(DIR_VENV, with_pip=True)
  print_out('PIP', FILE_TEST_REQUIREMENTS)
  code = subprocess.call([
    VENV_PYTHON, '-m', 'pip', 'install', '-q', '-r', FILE_TEST_REQUIREMENTS,
  ])
  if code:
    print_out('ERROR', 'pip install failed')
    return code
  os.makedirs(DIR_TEMP, exist_ok=True)
  with open(FILE_PIP_GUARD, 'w') as guard:
    guard.write('Prevents pip from running again until requirements change')
  return 0


def run_start(host, port):
  os.makedirs(DIR_STORAGE, exist_ok=True)
  print_out('START', 'http://%s:%s/' % (host, port))
  return subprocess.call([
    VENV_PYTHON, os.path.join(DIR_ROOT, 'devserver.py'),
    '--host', host, '--port', str(port),
  ])


def run_tests():
  return subprocess.call([
    VENV_PYTHON, '-W', 'ignore', '-m', 'unittest', 'discover',
    '-s', os.path.join(DIR_ROOT, 'tests'), '-p', '*_test.py',
  ])


def doctor():
  checks = [
    ('Python %d.%d+' % PYTHON_VERSION, sys.version_info[:2] >= PYTHON_VERSION),
    ('Git', bool(shutil.which('git'))),
    ('Node.js', bool(shutil.which('node'))),
    ('gcloud (for deploys)', bool(shutil.which('gcloud'))),
  ]
  for name, ok in checks:
    print_out('OK' if ok else 'NOT FOUND', name)
  return 0 if all(ok for _, ok in checks[:3]) else 1


def main():
  parser = argparse.ArgumentParser(description='Poures Club (gae-init) helper')
  parser.add_argument('-d', '--dependencies', action='store_true',
                      help='create temp/venv and install python dependencies')
  parser.add_argument('-s', '--start', action='store_true',
                      help='start the local server with App Engine API stubs')
  parser.add_argument('-o', '--host', default='127.0.0.1',
                      help='host of the local server')
  parser.add_argument('-p', '--port', default='8080',
                      help='port of the local server')
  parser.add_argument('-t', '--test', action='store_true', help='run the tests')
  parser.add_argument('-c', '--check', action='store_true',
                      help='check that the required tools are installed')
  parser.add_argument('-v', '--version', action='store_true',
                      help='show the gae-init version')
  # Accepted for compatibility with the old gulp tasks; ignored.
  parser.add_argument('--appserver-args', nargs=argparse.REMAINDER, default=[])
  args = parser.parse_args()

  if args.version:
    print_out('VERSION', __version__)
    return 0
  if args.check:
    return doctor()
  code = 0
  if args.dependencies or args.start or args.test:
    code = install_dependencies()
  if not code and args.test:
    code = run_tests()
  if not code and args.start:
    code = run_start(args.host, args.port)
  if not any([args.dependencies, args.start, args.test]):
    parser.print_help()
  return code


if __name__ == '__main__':
  sys.exit(main())
