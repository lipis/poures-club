"""The id of an ordinary iPhone with the newest iOS that is here."""

import json
import subprocess

listed = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'devices', 'available']))
runtimes = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'runtimes']))['runtimes']
ios = {r['identifier']: r for r in runtimes if r.get('platform', 'iOS') == 'iOS' and r['isAvailable']}
found = [
  ([int(n) for n in ios[runtime]['version'].split('.')], phone, ios[runtime])
  for runtime, phones in listed['devices'].items()
  if runtime in ios
  for phone in phones
  if phone['name'] == 'iPhone 17'
]
_, phone, runtime = max(found, key=lambda one: one[0])
print(phone['udid'], runtime['version'], phone['name'].replace(' ', '_'), runtime.get('runtimeRoot', ''))
