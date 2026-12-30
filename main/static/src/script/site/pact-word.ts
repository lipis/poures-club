// Which word is the one of two members, for site/pact.ts. The page has only its prints
// (pacts.prints_of()), so whatever somebody types gets one of its own.
import {asLatin} from '../common/keyboard';

/** 'Μπλε, Πόρτα!' -> 'μπλεπορτα', as pacts.letters(). */
export const plain = (text: string): string =>
  text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[^\p{L}\p{N}]/gu, '');

const printOf = async (text: string): Promise<string> => {
  const bytes = new TextEncoder().encode(text);
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  return Array.from(hash.slice(0, 10), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('');
};

/** The one of these plain texts that is the word, if any: as it is, or with the keyboard left in
 * Greek. pact: what the page has, its salt and then the prints. */
export const wordIn = async (
  pact: string,
  texts: string[],
): Promise<string | undefined> => {
  const [salt, ...prints] = pact.split(' ');
  const are = await Promise.all(
    texts.map(async (text) => {
      const ways = [text.replaceAll('ς', 'σ'), asLatin(text)];
      const theirs = await Promise.all(ways.map((way) => printOf(salt + way)));
      return theirs.some((print) => prints.includes(print));
    }),
  );
  return texts.find((_text, n) => are[n]);
};
