#!/usr/bin/env python3
"""Save what our members have public on Garmin Connect as main/garmin/records.json.

Garmin has no open feed, so all of it is pulled from a signed-in Garmin
Connect page (the steps are below) into JSON files. raw.json is {garmin id:
[personal record dicts]}. This keeps only what the pages of Marathon, Cycling
and Trails show:

  python3 bin/garmin_snapshot.py raw.json [totals.json [outings.json]]

totals.json is {garmin id: {"lifetime": metres}} and outings.json {garmin id:
[activity dicts]}. Without one of them, what is already saved of it stays, for
the people who are still in raw.json.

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
   The Trails club has no records on Garmin, so they are worked out from the
   activities (main/trails.py). Get only the ids in it, from
   https://poures.club/clubs/garmin/ids.json?club=trails. For each, and only when
   profileVisibility is "public", read
   /gc-api/activitylist-service/activities/<id>?start=0&limit=200, then
   start=200 and so on until activityList comes back empty. Keep the ones with
   privacy.typeKey "public" and an activityType.typeKey that is in GARMIN_TYPES or
   GARMIN_STEEP there, and of each only startTimeLocal, distance, duration,
   elevationGain, maxElevation and those two with eventType. Leave the name, the
   place and the id where they are: they say where somebody goes. Save {id:
   [activities]} as outings.json, with an empty list for whoever has none that
   everybody can see. That file isn't for the repository either.
4. Run this script and open a pull request. Don't commit the two files.
5. While you are in that tab: the pages that have every run of somebody, and the river of
   everybody's last twelve months, take what is new there straight away, with no pull
   request. The steps are in bin/garmin_pages.js.
"""

from datetime import date
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'main'))

import garmin_club  # noqa: E402
import trails  # noqa: E402

# The parts next to the records, in the order of their files, and who reads each.
PARTS = (('totals', garmin_club.snapshot_totals), ('trails', trails.snapshot))


def read(path):
  with open(path, encoding='utf-8') as text:
    return json.load(text)


def main(argv):
  if not 2 <= len(argv) <= 2 + len(PARTS):
    sys.exit(__doc__)
  data = garmin_club.snapshot(read(argv[1]), date.today())
  for i, (part, snapshot) in enumerate(PARTS):
    if len(argv) > i + 2:
      data[part] = snapshot(read(argv[i + 2]))
    else:
      saved = garmin_club.load().get(part) or {}
      data[part] = {key: row for key, row in saved.items() if key in data['people']}
  with open(garmin_club.RECORDS_PATH, 'w', encoding='utf-8') as out:
    json.dump(data, out, ensure_ascii=False, indent=2, sort_keys=True)
    out.write('\n')
  print(
    '%d people, %d records, %d of them on a mountain'
    % (
      len(data['people']),
      sum(len(records) for records in data['people'].values()),
      sum(map(bool, data['trails'].values())),
    )
  )


if __name__ == '__main__':
  main(sys.argv)
