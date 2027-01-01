// A name is found however it is written: Γιώργος, Giorgos, Yiorgos, giwrgos and the start
// of any of them. Greeks write their names in Latin letters in many ways, by the sound or
// by the look (Δημήτρης: Dimitris, Dhmhtrhs), so both what is looked for and where are
// brought to the same few letters. On the server that is greek.sounds(), for whole names.
//
// Some Latin letters are read in two ways, h as η or χ, x as ξ or χ and u as ου or υ. Such
// a word has a reading for each, and one that matches is enough.

const plain = (text: string): string =>
  text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

const OTHERS = 'αβγδεζηθικλμνξοπρσςτυφχψωабвгдежзиклмнопрстуфхцчшщыэюя';
const LATIN = [
  'a v g d e z i θ i k l m n ks o p r s s t i f χ ps o',
  'a v v g d e zh z i k l m n o p r s t ou f χ ts ch sh sch i e iou ia',
]
  .join(' ')
  .split(' ');

/** Every letter by itself, in Latin. What is half typed matches by this one: the o of an
 * ου, or the m of a μπ. */
const letters = (text: string): string =>
  Array.from(
    text
      .replace(/[ъь]/g, '')
      .replace(/ου/g, 'ou')
      .replace(/([αε])υ/g, '$1v'),
    (c) => LATIN[OTHERS.indexOf(c)] ?? c,
  )
    .join('')
    .replace(/(?<=\p{L})8|8(?=\p{L})/gu, 'θ')
    .replace(/(?<=\p{L})3|3(?=\p{L})/gu, 'ks')
    .replace(/ths(?!\p{L})/gu, 'tis') // Panagiwths
    .replace(/th/g, 'θ')
    .replace(/ch/g, 'χ')
    .replace(/c|q/g, 'k')
    .replace(/w/g, 'o');

type Rule = [from: RegExp, to: string];
const SOUNDS: Rule[] = [
  [/ph/g, 'f'],
  [/oy|ou/g, 'u'],
  [/ey(?!\p{L})/gu, 'i'], // Sergey
  [/y(?=[aeiou])/g, 'gi'],
  [/([ae])[uyf]/g, '$1v'],
  [/y/g, 'i'],
  [/mp|mb|b/g, 'v'],
  [/nt|nd/g, 'd'],
  [/gg|gk|ng/g, 'g'],
  [/j|dz/g, 'tz'],
  [/ei|oi/g, 'i'],
  [/ai/g, 'e'],
  [/eo/g, 'io'], // George and Γιώργος, Γεωργία and Γιωργία
  [/(\p{L})\1+/gu, '$1'],
];
// What the letters with two readings may be, in this order.
const TWO_WAYS: [is: RegExp, either: Rule[], or: Rule[]][] = [
  [/h/, [[/kh|h/g, 'χ']], [[/h/g, 'i']]],
  [/x/, [[/x/g, 'χ']], [[/x/g, 'ks']]],
  [/(?<![aeo])u/, [], [[/(?<![aeo])u/g, 'i']]],
];

const change = (text: string, rules: Rule[]): string =>
  rules.reduce((all, [from, to]) => all.replace(from, to), text);

const sounds = (text: string): string[] => {
  let readings = [letters(text).replace(/ph/g, 'f')];
  for (const [is, either, or] of TWO_WAYS) {
    readings = readings.flatMap((one) =>
      is.test(one) ? [change(one, either), change(one, or)] : [one],
    );
  }
  return [...new Set(readings.map((one) => change(one, SOUNDS)))];
};

interface Heard {
  plain: string;
  letters: string;
  sounds: string[];
}

/** hides: the end of an email, which would be in everybody's. */
const hear = (text: string): Heard => {
  const all = plain(text);
  const names = all.replace(/@\S*/g, ' ');
  return {plain: all, letters: letters(names), sounds: sounds(names)};
};

// The words that somebody typed, each read once and not again for every row.
const words = new Map<string, Heard>();
const wordOf = (typed: string): Heard => {
  let word = words.get(typed);
  if (!word) {
    if (words.size > 200) words.clear();
    word = hear(typed);
    words.set(typed, word);
  }
  return word;
};

/** Which words are in a text, in any spelling. It is read the first time somebody asks. */
export const finds = (search: string): ((typed: string) => boolean) => {
  let text: Heard | undefined;
  return (typed) => {
    text ??= hear(search);
    const word = wordOf(typed);
    if (text.plain.includes(word.plain)) return true;
    // Only the plain text has the emails and the phones: @gmail is no name.
    if (!/\p{L}/u.test(word.letters)) return false;
    if (text.letters.includes(word.letters)) return true;
    const {sounds: heard} = text;
    return word.sounds.some((one) => heard.some((all) => all.includes(one)));
  };
};
