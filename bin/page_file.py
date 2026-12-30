#!/usr/bin/env python3
"""Leave a file at the door of the page that it is for (main/control/page_files.py). It waits
there until whoever may add the file of that page puts it on, in Admin > Hidden pages.

  uv run bin/page_file.py THE-KEY PAGE FILE.json "What is new in it"

THE-KEY is a file with the private half of the key in main/page_file.py. It isn't in the
repository, and never should be. PAGE is the key of the page, such as 'band'. To try it on
your computer first:

  uv run bin/page_file.py THE-KEY PAGE FILE.json "What is new in it" --site http://localhost:8080

For another key: `uv run bin/page_file.py THE-KEY --new` writes the private half in that file
and prints the public one."""

import argparse
import base64
import os
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'main'))
import page_file  # noqa: E402


def new_key(path):
  from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

  key = Ed25519PrivateKey.generate()
  with open(path, 'x') as file:  # never over another one
    file.write(base64.b64encode(key.private_bytes_raw()).decode() + '\n')
  os.chmod(path, 0o600)
  print('PUBLIC_KEY = %r' % base64.b64encode(key.public_key().public_bytes_raw()).decode())


def leave(key_path, page, path, about, site):
  with open(key_path) as file:
    private_key = file.read().strip()
  with open(path, 'rb') as file:
    raw = file.read()
  headers = page_file.headers(private_key, page, raw, about, time.time())
  answer = requests.post(
    '%s/page-file/%s/' % (site.rstrip('/'), page), data=raw, headers=headers, timeout=120
  )
  if answer.status_code != 204:
    sys.exit('The site said %d. Nothing changed.' % answer.status_code)
  print('It is at the door: %d bytes for %r.' % (len(raw), page))


def main():
  parser = argparse.ArgumentParser(
    description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument('key', help='the file with the private key')
  parser.add_argument('page', nargs='?')
  parser.add_argument('file', nargs='?')
  parser.add_argument('about', nargs='?', help='what is new in it, in one line')
  parser.add_argument('--site', default='https://poures.club')
  parser.add_argument('--new', action='store_true', help='make a key')
  args = parser.parse_args()
  if args.new:
    new_key(args.key)
  elif args.about:
    leave(args.key, args.page, args.file, args.about, args.site)
  else:
    parser.error('It needs the page, the file and what is new in it')


if __name__ == '__main__':
  main()
