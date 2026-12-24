# Garmin records (Marathon and Cycling)

The Marathon (running) and Cycling clubs rank their members' Garmin Connect
personal records on `/clubs/marathon/` and `/clubs/cycling/`, one fun
ranking per record. The code is `main/garmin_club.py`.

- Members put their Garmin Connect id (the end of their profile link) on
  their profile while Marathon or Cycling is ticked.
- Only public records count: no public, no data. The profile shows the steps
  (Edit Profile > Show On Profile > Personal Records, Lifetime Totals
  and Last 12 Months, and Privacy Settings >
  Profile > Everyone).
- Garmin has no open feed, so the records are a snapshot in
  `main/garmin/records.json`, refreshed by hand. It's a bit of a warm-up, but
  it's four steps:
  1. Get the ids from `https://poures.club/clubs/garmin/ids.json`.
  2. In a signed-in Garmin Connect tab, for each id, fetch
     `/gc-api/personalrecord-service/personalrecord/prs/<id>?includeHistory=false`
     with the `connect-csrf-token` header set to the page's
     `meta[name="csrf-token"]`. For each record, fetch
     `/gc-api/activity-service/activity/<activityId>` the same way and copy
     its `eventTypeDTO.typeKey` onto the record as `eventType` (records set
     in an activity marked Race get a race badge), and its `summaryDTO`
     `distance`, `duration` and `averageHR` as `distance`, `duration` and
     `hr` (shown under each #1 with the pace or speed). Save `{id: answer}` as
     `raw.json`.
     Copy its `accessControlRuleDTO.typeKey` as `access` too: the script
     keeps the name, link and numbers of an activity only when that is
     `public`.
     A private profile answers with an error or nothing: leave it out.
     You may follow the member and see more than everyone does, so also fetch
     `/gc-api/userprofile-service/socialProfile/<id>`: unless
     `profileVisibility` is `public` and `showPersonalRecords` is true, save
     the id with an empty list.
  3. For the total distances, only when `profileVisibility` is `public`, save
     `totals.json` as `{id: {"lifetime": m, "running": m, "cycling": m}}`:
     - `lifetime`, if `showLifetimeTotals` is true: `totalDistance` from
       `/gc-api/userstats-service/statistics/<id>` (all sports together,
       Garmin doesn't split it).
     - `running` and `cycling`, if `showLast12Months` is true: the
       `totalDistance` of that `parentActivityType` summed over
       `/gc-api/userstats-service/statistics/monthly/<id>?ByParentType=true`.
       It answers with 13 months: leave out the oldest, as Garmin's own chart
       does.
  4. `python3 bin/garmin_snapshot.py raw.json totals.json`, then open a pull request.
