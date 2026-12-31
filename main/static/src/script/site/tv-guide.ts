// What a channel of Poures TV has on, by the clock of whoever watches (main/tv_guide.py, where
// the zones come from): for the TV itself (tv-programme.ts) and for the small set in the
// header, which only says what it is called (tune-in.ts).

/** Some hours of a day, until the next ones begin. days: the only ones that it is on, with the
 * Sunday as 0. date: 12-31, a day with a programme of its own. */
export type Hours = {
  start: number;
  title: string;
  days: number[] | null;
  date: string | null;
};

/** The zones of a day, in their order. Of two that begin together the one that is only for
 * some days wins on them, and on a date of its own nothing else is on. */
export const zonesOn = <Zone extends Hours>(
  zones: Zone[],
  day: Date,
): Zone[] => {
  const date = `${day.getMonth() + 1}-${day.getDate()}`;
  const found = new Map<number, Zone>();
  for (const zone of zones) if (zone.date === date) found.set(zone.start, zone);
  for (const zone of found.size ? [] : zones) {
    if (zone.date) continue;
    const isOurs = zone.days?.includes(day.getDay());
    if (isOurs || (!zone.days && !found.has(zone.start)))
      found.set(zone.start, zone);
  }
  return [...found.values()].sort((one, other) => one.start - other.start);
};

/** The one that is on. */
export const zoneAt = <Zone extends Hours>(
  zones: Zone[],
  at: Date,
): Zone | undefined =>
  zonesOn(zones, at)
    .filter(({start}) => start <= at.getHours())
    .pop();
