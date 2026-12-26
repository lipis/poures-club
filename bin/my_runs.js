// Pulls every run from Garmin Connect for the page /42195/ (main/my_runs.py).
//
// Open https://connect.garmin.com signed in, open the browser's console, paste
// all of this and press Enter. It downloads runs.json, which goes in at the
// bottom of the page. The runs already there stay, so with a day in SINCE
// ('2026-12-01') it takes only the ones from then on. If it stops with a 401,
// Garmin has forgotten who you are: reload the page and start again.
//
// The file has routes that start at a door. Never commit it: the repository is
// public.
(async () => {
  const SINCE = '';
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

  const found = [];
  for (let start = 0, more = true; more; start += 200) {
    const page = await get(
      `activitylist-service/activities/search/activities?start=${start}&limit=200&activityType=running`,
    );
    const wanted = page.filter((run) => run.startTimeLocal >= SINCE);
    // Only what is public counts, as in the clubs.
    found.push(...wanted.filter((run) => run.privacy?.typeKey === 'public'));
    more = page.length === 200 && wanted.length === page.length;
  }

  const pull = async (run) => {
    // The marathons are drawn big, and lap by lap.
    const long = round(run.distance) >= 42195;
    const activity = `activity-service/activity/${run.activityId}`;
    let path = '';
    if (run.hasPolyline) {
      const size = long ? 600 : run.distance > 20000 ? 160 : 110;
      const more = await get(
        `${activity}/details?maxChartSize=1&maxPolylineSize=${size}`,
      );
      const points = more.geoPolylineDTO?.polyline || [];
      path = encode(points.filter((point) => point.valid !== false));
    }
    let laps = [];
    if (long) {
      const more = await get(`${activity}/splits`);
      laps = (more.lapDTOs || [])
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
    const best = {};
    for (const meters of [1000, 5000, 10000, 21098, 42195]) {
      const seconds = run[`fastestSplit_${meters}`];
      if (seconds) best[meters] = round(seconds);
    }
    return {
      id: run.activityId,
      at: run.startTimeLocal.slice(0, 16),
      m: round(run.distance),
      s: round(run.duration),
      up: round(run.elevationGain),
      hr: round(run.averageHR),
      kcal: round(run.calories),
      steps: round(run.steps),
      place: run.locationName || '',
      name: (run.activityName || '').trim(),
      best,
      laps,
      path,
    };
  };

  const runs = [];
  while (runs.length < found.length) {
    const next = found.slice(runs.length, runs.length + 10);
    runs.push(...(await Promise.all(next.map(pull))));
    console.log(`${runs.length} / ${found.length}`);
  }

  const today = new Date().toLocaleDateString('sv');
  const file = new Blob([JSON.stringify({until: today, runs})]);
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  link.download = 'runs.json';
  link.click();
})();
