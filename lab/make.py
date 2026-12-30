"""The id of a phone by its name, with the newest iOS that is here. It makes one if need be."""

import json
import subprocess
import sys

name = sys.argv[1]
listed = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'devices', 'available']))
runtimes = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'runtimes']))['runtimes']
ios = [r for r in runtimes if r.get('platform', 'iOS') == 'iOS' and r['isAvailable']]
newest = max(ios, key=lambda r: [int(n) for n in r['version'].split('.')])
for phone in listed['devices'].get(newest['identifier'], []):
  if phone['name'] == name:
    print(phone['udid'], newest['version'])
    break
else:
  udid = subprocess.check_output(['xcrun', 'simctl', 'create', name, name, newest['identifier']], text=True).strip()
  print(udid, newest['version'])
