/** The word that goes with a number, out of those of i18n.counted(): the one and the many,
 * or in Russian its three: 1 день, 2 дня, 5 дней. */
export const wordFor = (n: number, words: string[]): string => {
  const rules = new Intl.PluralRules(document.documentElement.lang || 'el');
  const at = ['one', 'few'].indexOf(rules.select(n));
  return words[at < 0 ? words.length - 1 : at] ?? words[words.length - 1] ?? '';
};
