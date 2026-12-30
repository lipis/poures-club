#!/usr/bin/env python3
"""Save Garmin Connect personal records as main/garmin/records.json.

Garmin has no open feed, so the records are pulled from a signed-in Garmin
Connect page (the steps are below) into a JSON file of
{garmin id: [personal record dicts]}. This keeps only what the Marathon and
Cycling pages show:

  python3 bin/garmin_snapshot.py raw.json [totals.json]

totals.json is {garmin id: {"lifetime": metres}}. Without it the totals already
saved stay, for the people who are still in raw.json.

The steps, by hand. Only what is public counts: no public, no data.

1. Get the ids from https://poures.club/clubs/garmin/ids.json.
2. In a signed-in Garmin Connect tab send every request with the header
   connect-csrf-token set to the page's meta[name="csrf-token"]. For each id:
   - /gc-api/userprofile-service/socialProfile/<id>. You may follow the member
     and see more than everyone does, so unless profileVisibility is "public"
     and showPersonalRecords is true, save the id with an empty list. A private
     profile answers with an error or nothing: leave it out.
   - /gc-api/personalrecord-service/personalrecord/prs/<id>?includeHistory=false
     has the records.
   - For each record, /gc-api/activity-service/activity/<activityId>. Copy onto
     the record eventTypeDTO.typeKey as eventType, accessControlRuleDTO.typeKey
     as access (the name, link and numbers of an activity are kept only when it
     is "public"), and from summaryDTO distance, duration and averageHR as
     distance, duration and hr.
   Save {id: [records]} as raw.json.
3. Only when profileVisibility is "public" and showLifetimeTotals is true, save
   totalDistance from /gc-api/userstats-service/statistics/<id> (all sports
   together) in totals.json.
4. Run this script and open a pull request. Don't commit the two files.
5. While you are in that tab: the pages that have every run of somebody take what is
   new there straight away, with no pull request. The steps are in bin/garmin_pages.js.
"""

from datetime import date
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
  data = garmin_club.snapshot(raw, date.today())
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
