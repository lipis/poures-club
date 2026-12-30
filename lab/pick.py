"""The id of an iPhone with the newest iOS that is here (or the one that is asked for)."""

import json
import subprocess
import sys

wanted = sys.argv[1] if len(sys.argv) > 1 else ''
listed = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'devices', 'available']))
runtimes = json.loads(subprocess.check_output(['xcrun', 'simctl', 'list', '-j', 'runtimes']))['runtimes']
ios = [r for r in runtimes if r.get('platform', 'iOS') == 'iOS' and r['isAvailable'] and r['version'].startswith(wanted)]
ios.sort(key=lambda r: [int(n) for n in r['version'].split('.')])
runtime = ios[-1]
phones = [d for d in listed['devices'].get(runtime['identifier'], []) if d['name'].startswith('iPhone')]
order = ['iPhone 17', 'iPhone 18', 'iPhone 16', 'iPhone 17 Pro', 'iPhone 16 Pro']
phones.sort(key=lambda d: order.index(d['name']) if d['name'] in order else 99)
print(phones[0]['udid'], runtime['version'], runtime.get('runtimeRoot', ''), phones[0]['name'].replace(' ', '_'))
