"""Makes ready what Python needs to run the site: its code and its templates.

Python does that by itself, the first time that it needs each of them, and saves it for the
next time. On App Engine it can't save anything, so every new instance would do it all over
again, on a slow processor, while a visitor waits. So the deploy does it here, last thing
before the site goes up. Without it everything works, only later.

  uv run python bin/ready.py
"""

import compileall
import os
import py_compile
import re
import sys

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
sys.path.insert(0, MAIN)


def code(folder=MAIN):
  """By what is in each file and not by its date, because the upload changes that."""
  return compileall.compile_dir(
    folder,
    quiet=1,
    force=True,
    rx=re.compile(r'[/\\]main[/\\](lib|libdev|static)[/\\]'),
    invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
  )


def templates():
  import main
  import ready_made

  return ready_made.make(main.app.jinja_env)


if __name__ == '__main__':
  if not code():
    sys.exit('Some of the code of the site is not Python')
  print('Ready: the code, and %d templates' % templates())
