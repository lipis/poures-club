// Whoever is at the microphone of Poures Radio (site/station.ts): the phone itself reads the words
// out, as it does for the umpire of a live match (live-voice.ts). They come with the page in its
// own language, and in English for a phone with no voice for that one.
//
// They are on the page too, one sentence at a time, and that goes on by itself when nobody reads
// them: on a phone with no voice at all, for whoever wants only the music, and where the system
// doesn't let a page talk.
import {hush, PLACES, umpire} from './live-voice';

/** The same line in every language that it may be said in, the best one first. */
export type Words = [lang: string, line: string][];

const KEY = 'station-voice'; // in the browser, for whoever wants only the music
const LATE = 2500; // ms for a voice to begin, and then there is none
const LETTER = 62; // ms, to read one
const MOMENT = 900; // ms, before the next sentence

export const isAloud = (): boolean => localStorage.getItem(KEY) !== 'off';
export const setAloud = (isOn: boolean): void => {
  if (isOn) localStorage.removeItem(KEY);
  else localStorage.setItem(KEY, 'off');
};

let count = 0; // of what was told. Whoever isn't the last one any more stops
let isTalking = false;

const wait = (ms: number): Promise<void> =>
  new Promise((done) => window.setTimeout(done, ms));

const sentences = (line: string): string[] =>
  line.replace(/([.;!?])\s+/g, '$1\n').split('\n');

/** What only eyes understand, for whoever listens: 6–4 is 6 4. */
const spoken = (text: string): string =>
  text.replace(/(\d)\s?[–-]\s?(\d)/g, '$1 $2').replace(/\s[–-]\s/g, ', ');

const read = (
  text: string,
  lang: string,
  begins: () => void,
): Promise<boolean> =>
  new Promise((done) => {
    const speech = new SpeechSynthesisUtterance(spoken(text));
    speech.lang = PLACES[lang] ?? lang;
    speech.voice = umpire(lang) ?? null;
    speech.pitch = 1.05;
    const late = window.setTimeout(() => {
      hush();
      done(false);
    }, LATE);
    speech.onstart = () => {
      window.clearTimeout(late);
      begins();
      // Some of them never say that they are done.
      window.setTimeout(() => done(true), 3 * LETTER * text.length + 4000);
    };
    speech.onend = () => done(true);
    speech.onerror = () => done(false);
    window.speechSynthesis.speak(speech);
  });

/** In the tap that turns the radio on. A browser lets a page talk from then on, and not before. */
export const greet = (): void => {
  if (!('speechSynthesis' in window) || !isAloud()) return;
  const speech = new SpeechSynthesisUtterance('Poures Radio');
  speech.lang = 'en-GB';
  speech.voice = umpire('en') ?? null;
  window.speechSynthesis.speak(speech);
};

/** Says these, one after the other. show: writes the sentence that is being said, and '' after the
 * last one. begins: there really is a voice. */
export const tell = async (
  lines: Words[],
  show: (text: string) => void,
  begins: () => void,
): Promise<void> => {
  count += 1;
  const mine = count;
  isTalking = true;
  let canTalk = 'speechSynthesis' in window;
  for (const words of lines) {
    const [own] = words;
    const [lang, line] = words.find(([one]) => umpire(one)) ?? own;
    // In another language its sentences can be others, so what is written stays as a whole.
    const isOwn = lang === own[0];
    if (!isOwn) show(own[1]);
    for (const text of sentences(line)) {
      if (isOwn) show(text);
      const isHeard = canTalk && isAloud() && (await read(text, lang, begins));
      if (mine !== count) return;
      if (isHeard) continue;
      // Once it has no voice it isn't asked again, or everything would come late.
      if (isAloud()) canTalk = false;
      await wait(LETTER * text.length + MOMENT);
      if (mine !== count) return;
    }
  }
  isTalking = false;
  show('');
};

/** Not one more word. */
export const quiet = (): void => {
  count += 1;
  if (isTalking) hush();
  isTalking = false;
};
