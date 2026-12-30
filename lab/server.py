"""The page that the lab opens in Safari. Everything it notices goes in the log."""

import http.server
import json
import os
import sys
import time
import urllib.parse

OUT = sys.argv[1]
SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site')
STARTED = time.time()

MANIFEST = {
  'id': '/',
  'name': 'Poures Lab',
  'short_name': 'Lab',
  'start_url': '/?app=1',
  'scope': '/',
  'display': 'standalone',
  'icons': [{'src': '/icon.png', 'sizes': '180x180', 'type': 'image/png'}],
}


def note(text):
  line = '%7.2f %s' % (time.time() - STARTED, text)
  print(line, flush=True)
  with open(os.path.join(OUT, 'page.log'), 'a') as log:
    log.write(line + '\n')


class Handler(http.server.BaseHTTPRequestHandler):
  def log_message(self, *args):
    pass

  def reply(self, body, kind='text/html; charset=utf-8', **headers):
    self.send_response(200)
    self.send_header('Content-Type', kind)
    self.send_header('Cache-Control', 'no-store')
    for name, values in headers.items():
      for value in values:
        self.send_header(name.replace('_', '-'), value)
    self.end_headers()
    self.wfile.write(body)

  def do_GET(self):
    url = urllib.parse.urlsplit(self.path)
    if url.path == '/log':
      note(urllib.parse.unquote(url.query))
      return self.reply(b'')
    if url.path == '/manifest.json':
      note('GET manifest cookies=%r' % self.headers.get('Cookie', ''))
      return self.reply(json.dumps(MANIFEST).encode(), 'application/manifest+json')
    if url.path == '/icon.png':
      with open(os.path.join(SITE, 'icon.png'), 'rb') as icon:
        return self.reply(icon.read(), 'image/png')
    if url.path == '/sw.js':
      return self.reply(b'self.addEventListener("fetch", () => {});', 'text/javascript')
    if url.path not in ('/', '/index.html'):
      note('404 %s' % self.path)
      return self.send_error(404)
    cookies = self.headers.get('Cookie', '')
    note('GET %s cookies=%r' % (self.path, cookies))
    with open(os.path.join(SITE, 'index.html'), encoding='utf-8') as page:
      body = page.read().replace('COOKIES', cookies or 'none')
    fresh = []
    if 'kept=' not in cookies:
      fresh = [
        'kept=yes; Path=/; HttpOnly; SameSite=Lax; Max-Age=31536000',
        'session=yes; Path=/; HttpOnly; SameSite=Lax',
      ]
    return self.reply(body.encode(), Set_Cookie=fresh)


http.server.ThreadingHTTPServer(('127.0.0.1', 8123), Handler).serve_forever()
