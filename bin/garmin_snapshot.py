#!/usr/bin/env python3
"""Save Garmin Connect personal records as main/garmin/records.json.

Garmin has no open feed, so the records are pulled from a signed-in Garmin
Connect page (see docs/garmin.md) into a JSON file of
{garmin id: [personal record dicts]}. This keeps only what the Marathon and
Cycling pages show:

  python3 bin/garmin_snapshot.py raw.json [totals.json]

totals.json is {garmin id: {"lifetime": metres}}. Without it the totals already
saved stay, for the people who are still in raw.json.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'main'))

import garmin_club  # noqa: E402


def main(argv):
  if len(argv) not in (2, 3):
    sys.exit(__doc__)
  with open(argv[1], encoding='utf-8') as text:
    raw = json.load(text)
  data = garmin_club.snapshot(raw)
  if len(argv) == 3:
    with open(argv[2], encoding='utf-8') as text:
      data['totals'] = garmin_club.snapshot_totals(json.load(text))
  else:
    saved = garmin_club.load().get('totals') or {}
    data['totals'] = {key: row for key, row in saved.items() if key in data['people']}
  with open(garmin_club.RECORDS_PATH, 'w', encoding='utf-8') as out:
    json.dump(data, out, ensure_ascii=False, indent=2, sort_keys=True)
    out.write('\n')
  print(
    '%d people, %d records' % (len(data['people']), sum(len(r) for r in data['people'].values()))
  )


if __name__ == '__main__':
  main(sys.argv)
