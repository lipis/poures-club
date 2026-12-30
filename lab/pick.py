"""The id of an ordinary iPhone with the newest iOS that is here, below $LAB_BELOW."""

import json
import os
import subprocess

listed = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'devices', 'available']))
runtimes = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'runtimes']))['runtimes']
ios = {r['identifier']: r for r in runtimes if r.get('platform', 'iOS') == 'iOS' and r['isAvailable']}
found = [
  ([int(n) for n in ios[runtime]['version'].split('.')], phone, ios[runtime])
  for runtime, phones in listed['devices'].items()
  if runtime in ios
  for phone in phones
  if phone['name'] in ('iPhone 16', 'iPhone 17')
]
below = int(os.environ.get('LAB_BELOW', '99'))
found = [one for one in found if one[0][0] < below]
_, phone, runtime = max(found, key=lambda one: (one[0], one[1]['name']))
print(phone['udid'], runtime['version'], phone['name'].replace(' ', '_'), runtime.get('runtimeRoot', ''))
