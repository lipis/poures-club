// What a race says about a VO2 max, and the other way around (metrisis.py). It is the formula of
// Jack Daniels and Jimmy Gilbert (Oxygen Power, 1979): what a speed costs, and how much of what
// somebody has they can spend for that long. Nobody was measured for it.

/** What it costs to run so many metres a minute, in ml of oxygen per kilo and minute. */
const cost = (speed: number): number =>
  -4.6 + 0.182258 * speed + 0.000104 * speed * speed;

/** How much of their VO2 max somebody can spend in a race of so many minutes. */
const share = (minutes: number): number =>
  0.8 +
  0.1894393 * Math.exp(-0.012778 * minutes) +
  0.2989558 * Math.exp(-0.1932605 * minutes);

export const vo2Of = (meters: number, seconds: number): number => {
  const minutes = seconds / 60;
  return cost(meters / minutes) / share(minutes);
};

/** The time of a race for somebody with such a VO2 max. */
export const secondsFor = (vo2: number, meters: number): number => {
  let fast = meters / 10; // ten metres a second, and a slow walk
  let slow = meters;
  while (slow - fast > 0.01) {
    const middle = (fast + slow) / 2;
    if (vo2Of(meters, middle) > vo2) fast = middle;
    else slow = middle;
  }
  return slow;
};

/** The speed on the treadmill where they have nothing more to give, in km/h. */
export const topSpeed = (vo2: number): number => {
  const b = 0.182258;
  const a = 0.000104;
  const speed = (-b + Math.sqrt(b * b + 4 * a * (vo2 + 4.6))) / (2 * a);
  return (speed * 60) / 1000;
};

/** 24:31, or 3:05:09. */
export const clock = (seconds: number): string => {
  const all = Math.round(seconds);
  const two = (n: number): string => String(n).padStart(2, '0');
  const hours = Math.floor(all / 3600);
  const minutes = Math.floor((all % 3600) / 60);
  const rest = two(all % 60);
  return hours ? `${hours}:${two(minutes)}:${rest}` : `${minutes}:${rest}`;
};
