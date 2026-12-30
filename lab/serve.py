"""The site itself on port 8443 of $LAB_HOST, a name that means this computer here, and
that the simulated iPhone trusts."""

import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import devserver  # noqa: E402
from werkzeug.serving import WSGIRequestHandler  # noqa: E402
from werkzeug.serving import run_simple  # noqa: E402

OUT = sys.argv[1]
HOST = os.environ.get('LAB_HOST', 'localhost')


class Handler(WSGIRequestHandler):
  """One line for every request: what for, the answer, and which cookies came with it."""

  def log_request(self, code='-', size='-'):
    if self.path.startswith('/p/'):
      return
    names = sorted(part.split('=')[0].strip() for part in self.headers.get('Cookie', '').split(';'))
    where = self.headers.get('User-Agent', '').split('like Gecko) ')[-1].replace(' ', '_')[:60]
    with open(os.path.join(OUT, 'site.log'), 'a') as log:
      log.write('SITE %s %s %s %s cookies=%s\n' % (where, self.command, self.path[:90], code, ','.join(names)))


# What reaches the page of every tap, for /app/?turn=1.
WATCH = b"""<script>
for (const type of ['touchstart', 'touchend', 'touchcancel', 'pointerdown', 'pointerup', 'pointercancel', 'mouseover', 'mousedown', 'click'])
  addEventListener(type, (e) => navigator.sendBeacon('/lab-saw/' + type + '/' + Math.round(performance.now()) + '/' + (e.target.className || e.target.tagName) + '/' + e.defaultPrevented), {capture: true, passive: true});
</script></head>"""


# And what the phone answers to the site about the notifications, on every page.
ANSWERS = b"""<script>
(() => {
  const saw = (...what) => navigator.sendBeacon('/lab-saw/' + what.map((one) => encodeURIComponent(String(one).slice(0, 110))).join('/'));
  if (navigator.standalone) saw('in-the-app', window.PushManager ? 'push' : 'no-push', window.Notification?.permission);
  const where = navigator.standalone ? 'app' : 'safari';
  addEventListener('DOMContentLoaded', () => {
    saw('read', where, location.pathname, Math.round(performance.now()));
    requestAnimationFrame(() => requestAnimationFrame(() => saw('painted', where, location.pathname, Math.round(performance.now()))));
  });
  addEventListener('load', () => saw('loaded', where, location.pathname, Math.round(performance.now())));
  if (window.PushManager) {
    const real = PushManager.prototype.subscribe;
    PushManager.prototype.subscribe = function (...args) {
      saw('subscribe', Notification.permission);
      return real.apply(this, args).then(
        (sub) => { saw('subscribed', sub.endpoint.slice(0, 40)); return sub; },
        (e) => { saw('failed', e.name, e.message); throw e; },
      );
    };
  }
  addEventListener('error', (e) => saw('error', e.message));
  addEventListener('unhandledrejection', (e) => saw('unhandled', e.reason));
})();
</script></head>"""


def watched(app):
  def call(environ, start_response):
    if environ['PATH_INFO'].startswith('/lab-saw/'):
      start_response('204 No Content', [])
      return [b'']
    if environ['PATH_INFO'] not in ('/', '/app/'):
      return app(environ, start_response)
    script = WATCH if 'turn=' in environ.get('QUERY_STRING', '') else ANSWERS
    environ.pop('HTTP_ACCEPT_ENCODING', None)
    kept = []

    def start(status, headers, exc_info=None):
      kept[:] = [status, headers]

    page = b''.join(app(environ, start)).replace(b'</head>', script, 1)
    headers = [(name, value) for name, value in kept[1] if name.lower() != 'content-length']
    start_response(kept[0], headers + [('Content-Length', str(len(page)))])
    return [page]

  return call


def secure(app):
  """Whatever the site sends the phone to is on https."""

  def call(environ, start_response):
    def start(status, headers, exc_info=None):
      fixed = [
        (name, value.replace('http%3A//' + HOST, 'https%3A//' + HOST).replace('http://' + HOST, 'https://' + HOST))
        if name.lower() == 'location' else (name, value)
        for name, value in headers
      ]
      return start_response(status, fixed, exc_info)

    return app(environ, start)

  return call


bed = devserver.activate_stubs()
threading.Thread(target=devserver.run_tasks_forever, args=(bed,), daemon=True).start()
run_simple(
  '127.0.0.1', 8443, secure(watched(devserver.create_app())), threaded=True, use_reloader=False,
  ssl_context=(os.path.join(OUT, 'cert.pem'), os.path.join(OUT, 'key.pem')), request_handler=Handler,
)
