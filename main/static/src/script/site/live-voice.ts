// The voice of the umpire on the broadcast of a live match, for whoever has turned the
// sound on (Lipis, 2026-12-30): the phone itself reads the calls out. They come with the
// page (control/live.aloud()) in the languages it may say them in, the best one first, and
// a phone that has no voice for that one takes the next. The page of the chair never speaks.

/** What it may have to say, by what it is for. */
type Words = Record<'call' | 'mash' | 'quiet' | 'time' | 'wrong', string>;

export const PLACES: Record<string, string> = {
  el: 'el-GR',
  en: 'en-GB',
  es: 'es-ES',
  da: 'da-DK',
  ru: 'ru-RU',
};
// The names of the voices that suit an umpire, where there is one of them.
const UMPIRES = /nestoras|nikos|stefanos|daniel|arthur|george|uk english male/i;

const voices = (): SpeechSynthesisVoice[] =>
  'speechSynthesis' in window ? window.speechSynthesis.getVoices() : [];

/** The best voice of this phone for a language, which it calls el-GR, el_GR or ell-GRC. The radio
 * has the same one (station-voice.ts). */
export const umpire = (lang: string): SpeechSynthesisVoice | undefined => {
  const isIt = new RegExp(`^${lang}[a-z]?([-_]|$)`, 'i');
  const found = voices().filter((voice) => isIt.test(voice.lang));
  return (
    found.find(({name}) => UMPIRES.test(name)) ??
    found.find((voice) => /gb/i.test(voice.lang)) ??
    found[0]
  );
};

/** Some browsers look for their voices only when somebody asks, and take a moment. */
export const findVoices = (): void => void voices();

export const hush = (): void => {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
};

/** Says these words of the page, instead of whatever it was still saying. */
export const say = (page: HTMLElement, ...what: (keyof Words)[]): void => {
  if (!('speechSynthesis' in window) || document.hidden) return;
  const lines: [string, Words][] = JSON.parse(page.dataset.aloud || '[]');
  // A browser that doesn't tell which voices it has is asked for the first language.
  const line = lines.find(([lang]) => umpire(lang)) ?? lines[0];
  if (!line) return;
  const [lang, words] = line;
  const text = what
    .map((one) => words[one])
    .join(' ')
    .trim();
  if (!text) return;
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = PLACES[lang];
  speech.voice = umpire(lang) ?? null;
  speech.rate = 0.95;
  speech.pitch = 0.9;
  const {speaking, pending} = window.speechSynthesis;
  // Some browsers lose what comes right after a cancel, so only when there is a reason.
  if (speaking || pending) hush();
  window.speechSynthesis.speak(speech);
};
