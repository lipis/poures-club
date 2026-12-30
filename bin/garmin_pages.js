// The pull from Garmin for the pages that have every run of somebody: what is
// new there goes straight to the site (main/control/garmin_pull.py).
//
// 1. Signed in on the site, open https://poures.club/clubs/garmin/pull.json and
//    put all that it says in the place of the JOB below. Its pass lasts for a
//    quarter of an hour.
// 2. Open https://connect.garmin.com signed in, open the browser's console,
//    paste all of this and press Enter. At the end it says how many are new on
//    each page. If it stops with a 401, Garmin has forgotten who you are:
//    reload the page and start again.
//
// Only what is public there counts, as in the clubs. A route starts at
// somebody's door, so none of this goes in the repository, which is public too.
// Without a `to` it sends nothing, and gives back what it found.
(async () => {
  const JOB = {pass: '', to: '', pages: []};

  const headers = {
    'connect-csrf-token': document.querySelector('meta[name=csrf-token]')
      .content,
  };
  const get = async (path, tries = 3) => {
    const response = await fetch(`/gc-api/${path}`, {headers});
    if (response.ok) return response.json();
    if (tries < 2) throw new Error(`${response.status} ${path}`);
    await new Promise((done) => setTimeout(done, 5000));
    return get(path, tries - 1);
  };
  const round = (value) => Math.round(value || 0);
  const tenth = (value) => Math.round((value || 0) * 10) / 10;

  // Google's encoded polyline, five decimals.
  const encode = (points) => {
    let [text, last] = ['', [0, 0]];
    for (const {lat, lon} of points) {
      const spot = [Math.round(lat * 1e5), Math.round(lon * 1e5)];
      for (const axis of [0, 1]) {
        const step = spot[axis] - last[axis];
        let value = step < 0 ? ~(step << 1) : step << 1;
        while (value >= 32) {
          text += String.fromCharCode((32 | (value & 31)) + 63);
          value >>= 5;
        }
        text += String.fromCharCode(value + 63);
      }
      last = spot;
    }
    return text;
  };

  // One run or ride, as my_runs.clean() and road.clean() want it.
  const read = async (one, onFoot) => {
    const far = round(one.distance);
    // These are drawn big, and the marathons lap by lap.
    const long = far >= (onFoot ? 42195 : 180000);
    const activity = `activity-service/activity/${one.activityId}`;
    const row = {
      id: one.activityId,
      at: one.startTimeLocal.slice(0, 16),
      m: far,
      s: round(one.duration),
      up: round(one.elevationGain),
      hr: round(one.averageHR),
      kcal: round(one.calories),
      steps: round(one.steps),
      place: one.locationName || '',
      name: (one.activityName || '').trim(),
      best: {},
      laps: [],
      path: '',
    };
    for (const meters of [1000, 5000, 10000, 21098, 42195]) {
      const seconds = one[`fastestSplit_${meters}`];
      if (seconds) row.best[meters] = round(seconds);
    }
    if (one.hasPolyline) {
      const some = far > (onFoot ? 20000 : 50000) ? 160 : 110;
      const spots = long ? (onFoot ? 600 : 1500) : some;
      const {geoPolylineDTO: line} = await get(
        `${activity}/details?maxChartSize=1&maxPolylineSize=${spots}`,
      );
      const points = line?.polyline || [];
      row.path = encode(points.filter((point) => point.valid !== false));
    }
    if (onFoot && long) {
      const {lapDTOs: laps} = await get(`${activity}/splits`);
      row.laps = (laps || [])
        .filter((lap) => lap.distance > 0 && lap.duration > 0)
        .map((lap) => [
          tenth(lap.distance),
          tenth(lap.duration),
          tenth(lap.elapsedDuration),
          round(lap.averageHR),
          tenth(lap.elevationGain),
          tenth(lap.elevationLoss),
        ]);
    }
    // A mountain: how high it was, along the way.
    if (onFoot && one.elevationGain >= 700 && far > 3000) {
      const chart = await get(
        `${activity}/details?maxChartSize=160&maxPolylineSize=1`,
      );
      const at = Object.fromEntries(
        chart.metricDescriptors.map((what) => [what.key, what.metricsIndex]),
      );
      const heights = chart.activityDetailMetrics
        .map(({metrics}) => [
          metrics[at.sumDistance],
          metrics[at.directElevation] ?? metrics[at.directCorrectedElevation],
        ])
        .filter((spot) => spot.every(Number.isFinite))
        .map((spot) => spot.map(round));
      if (heights.length > 1 && heights.at(-1)[0] > heights[0][0])
        row.heights = heights;
    }
    return row;
  };

  // What is public of theirs from that day on.
  const since = async ({id, since: day}) => {
    const found = [];
    for (let start = 0, more = true; more; start += 200) {
      const {activityList: list} = await get(
        `activitylist-service/activities/${id}?start=${start}&limit=200`,
      );
      const later = list.filter((one) => one.startTimeLocal >= day);
      found.push(...later.filter((one) => one.privacy?.typeKey === 'public'));
      more = list.length === 200 && later.length > 0;
    }
    return found;
  };

  const told = {};
  for (const page of JOB.pages) {
    const found = await since(page);
    const file = {
      since: page.since,
      until: new Date().toLocaleDateString('sv'),
    };
    for (const [sport, type] of Object.entries(page.sports)) {
      const of = found.filter(({activityType: {typeId, parentTypeId}}) =>
        [typeId, parentTypeId].includes(type),
      );
      file[sport] = [];
      while (file[sport].length < of.length) {
        const next = of.slice(file[sport].length, file[sport].length + 10);
        const read10 = next.map((one) => read(one, sport === 'runs'));
        file[sport].push(...(await Promise.all(read10)));
        console.log(page.page, sport, file[sport].length, 'of', of.length);
      }
    }
    if (JOB.to) {
      const body = new FormData();
      body.append('pass', JOB.pass);
      body.append('page', page.page);
      body.append('file', new Blob([JSON.stringify(file)]), 'file.json');
      const answer = await fetch(JOB.to, {method: 'POST', body});
      told[page.page] = await answer.json();
    } else {
      told[page.page] = file;
    }
  }
  console.log(told);
  return told;
})();
