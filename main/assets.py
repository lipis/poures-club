"""Built front-end files: the hashed names Vite wrote to vite-manifest.json.

`pnpm build` (Vite) compiles main/static/src into main/static/dist and copies
its manifest here, so templates can link the current files:

  <link rel="stylesheet" href="{{asset('style.css')}}">
  <script src="{{asset('main.ts')}}"></script>
"""

import functools
import json
import os

import config

MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vite-manifest.json')
BASE = '/p/dist/'


@functools.cache
def _manifest(mtime):
  with open(MANIFEST, encoding='utf-8') as manifest:
    return json.load(manifest)


def manifest():
  try:
    mtime = os.path.getmtime(MANIFEST)
  except OSError:
    return {}
  # Production reads it once; locally a rebuild (pnpm watch) is picked up.
  return _manifest(mtime if config.DEVELOPMENT else 0)


def asset(name):
  """URL of a built entry ('main.ts', 'style.css') or a file it pulls in,
  found by the start of its original file name ('inter-greek-opsz-normal')."""
  files = manifest()
  if name in files:
    return BASE + files[name]['file']
  for item in files.values():
    for path in item.get('assets', []):
      if os.path.basename(path).startswith(name + '-'):
        return BASE + path
  return BASE + name
