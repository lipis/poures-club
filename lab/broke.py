"""What broke on the simulated iPhone: its crash reports, in a few lines each."""

import glob
import json
import os

found = sorted(glob.glob(os.path.expanduser('~/Library/Logs/DiagnosticReports/**/*.ips'), recursive=True), key=os.path.getmtime)
print('BROKE %d reports' % len(found))
for path in found[-14:]:
  try:
    head, body = open(path).read().split('\n', 1)
    head, body = json.loads(head), json.loads(body)
  except ValueError as error:
    print('BROKE', os.path.basename(path), error)
    continue
  print('BROKE %s at %s: %s | %s | %s' % (
    body.get('procName'), body.get('captureTime'), body.get('exception'), body.get('termination'), body.get('asi'),
  ))
  images = body.get('usedImages', [])
  for thread in body.get('threads', []):
    if thread.get('triggered'):
      for frame in thread.get('frames', [])[:14]:
        image = images[frame['imageIndex']].get('name', '') if frame.get('imageIndex', -1) < len(images) else ''
        print('BROKE    %s %s' % (image, frame.get('symbol', '')[:150]))
