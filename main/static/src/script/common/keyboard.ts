// A keyboard that was left in Greek.
const KEYS = new Map(
  Array.from(';ςερτυθιοπασδφγηξκλζχψωβνμ', (key, i) => [
    key,
    'qwertyuiopasdfghjklzxcvbnm'[i],
  ]),
);

/** What the same keys type in English: 'ωολψανο' -> 'volcano'. Needs small letters. */
export const asLatin = (text: string): string =>
  Array.from(text, (key) => KEYS.get(key) || key).join('');
