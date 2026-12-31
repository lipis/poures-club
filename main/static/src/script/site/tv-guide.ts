// What a channel of Poures TV has on, by the clock of whoever watches (main/tv_guide.py, where
// the zones come from): for the TV itself (tv-programme.ts) and for the small set in the
// header, which only says what it is called (tune-in.ts).

/** Some hours of a day, until the next ones begin. days: the only ones that it is on, with the
 * Sunday as 0. date: 12-31, a day with a programme of its own. from, until: two moments, of one
 * that is there for a night of its own, whatever time that is where whoever watches is. */
export type Hours = {
  start: number;
  title: string;
  days: number[] | null;
  date: string | null;
  from?: string;
  until?: string;
};

/** The zones of a day, in their order. Of two that begin together the one that is only for
 * some days wins on them, and on a date of its own nothing else is on. One with a moment that it
 * begins and one that it ends takes the place of all that begin in between. */
export const zonesOn = <Zone extends Hours>(
  zones: Zone[],
  day: Date,
): Zone[] => {
  const date = `${day.getMonth() + 1}-${day.getDate()}`;
  const found = new Map<number, Zone>();
  for (const zone of zones) if (zone.date === date) found.set(zone.start, zone);
  for (const zone of found.size ? [] : zones) {
    if (zone.date || zone.from) continue;
    const isOurs = zone.days?.includes(day.getDay());
    if (isOurs || (!zone.days && !found.has(zone.start)))
      found.set(zone.start, zone);
  }
  const first = new Date(day).setHours(0, 0, 0, 0);
  const last = new Date(day).setHours(24, 0, 0, 0);
  for (const zone of zones) {
    const [from, until] = [zone.from, zone.until].map((at) =>
      Date.parse(at ?? ''),
    );
    if (!(from < last && until > first)) continue;
    const start = from > first ? new Date(from).getHours() : 0;
    const end = until < last ? new Date(until).getHours() : 24;
    for (const other of found.keys())
      if (other === start || (other > start && other < end))
        found.delete(other);
    found.set(start, {...zone, start});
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
