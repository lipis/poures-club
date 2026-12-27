// The rally on the tennis pages (main/rally.py says why there is so little about it
// here). A tap on a mark shows it from near, on the court it stands for.
import {all} from '../common/dom';
import {refresh} from '../common/nav';
import {pageSignal} from '../common/page';
import {onTap, still} from './eggs';
import {play, pockOn, type Sound} from './pock';

// A second tap on the mark is not one to close it.
const TAP_GAP_MS = 400;
// When things happen in it, in seconds. The styles (rally.css) go by the same.
const LANDS = 0.32;
const OPENS = 0.7;
const LID_LANDS = 0.72;

///////////////////////////////////////////////////////////////////////////////
// The drawings
///////////////////////////////////////////////////////////////////////////////
const COURT =
  '<svg class="rally-court" viewBox="0 0 320 320" preserveAspectRatio="none"><path d="M-20 262L340 214M232 330L196-20"/></svg>';

const RADIUS = 44;
const GOLDEN_ANGLE = 2.39996;
/** The felt as short hairs, all over it or along its edge. The same ones every time. */
const hairs = (count: number, edge: boolean): string =>
  Array.from({length: count}, (_, i) => {
    const angle = i * GOLDEN_ANGLE;
    const far = edge ? RADIUS : RADIUS * Math.sqrt((i + 0.5) / count);
    const lean = edge ? angle + 0.9 : angle * 3.1;
    const long = edge ? 3.4 : 2.6;
    const at = [
      50 + far * Math.cos(angle),
      50 + far * Math.sin(angle),
      long * Math.cos(lean),
      long * Math.sin(lean),
    ].map((value) => value.toFixed(1));
    return `M${at[0]} ${at[1]}l${at[2]} ${at[3]}`;
  }).join('');

const face = (ink = ''): string => `
<path class="rally-hair" d="${hairs(74, true)}"/>
<circle class="rally-dark" cx="50" cy="50" r="${RADIUS}"/>
<g clip-path="url(#rally-round)">
<circle class="rally-felt" cx="45" cy="43" r="${RADIUS}"/>
<path class="rally-hair is-in" d="${hairs(150, false)}"/>
<path class="rally-worn" d="M16 60c6-6 17-7 22-1s-1 14-9 15-20-7-13-14zM66 21c7-4 17-1 19 5s-3 11-10 11-17-11-9-16z"/>
<path class="rally-dirt" d="M58 82c8-9 23-14 30-12 2 8-10 21-22 23-8 0-13-6-8-11zM9 40c5-5 11-3 12 3s-5 12-10 10-6-9-2-13z"/>
<path class="rally-seam" d="M-2 20C22 39 78 39 102 20M-2 80C22 63 78 63 102 80"/>
</g>
<circle class="rally-line" cx="50" cy="50" r="${RADIUS}"/>${ink}`;

const ROUND = `<defs><clipPath id="rally-round"><circle cx="50" cy="50" r="${RADIUS}"/></clipPath></defs>`;

const ball = (text: string): string => {
  const size = Math.min(36, 150 / text.length);
  return `<svg class="rally-ball" viewBox="0 0 100 100">${ROUND}
<circle class="rally-shade" cx="58" cy="60" r="${RADIUS}"/>
<g class="rally-drops"><g transform="rotate(-13 50 50)">${face(
    `<text class="rally-ink" x="50" y="${50 + size * 0.34}" font-size="${size}">${text}</text>`,
  )}</g></g></svg>`;
};

const inside = (y: number, turn: number, top = ''): string =>
  `<g class="${top}"><g transform="translate(30 ${y - 50}) rotate(${turn} 50 50)">${face()}</g></g>`;

// Nothing to count yet: for ever.
const EVER =
  '<path class="rally-ever" d="M70 235c-7-10-18-14-23-7s0 15 7 13 11-17 19-17 9 13 2 14-10-6-15-10"/>';

const can = (text: string): string => `
<svg class="rally-can" viewBox="0 0 240 344">${ROUND}
<path class="rally-shade" d="M44 62h100q10 0 12 10l36 238q0 12-12 12H86z"/>
<rect class="rally-back" x="30" y="40" width="100" height="280" rx="12"/>
${inside(272, 24)}${inside(184, -32)}
<g class="rally-puff"><circle cx="50" cy="30" r="12"/><circle cx="110" cy="30" r="12"/><circle cx="66" cy="16" r="15"/><circle cx="96" cy="14" r="14"/><circle cx="42" cy="12" r="7"/><circle cx="120" cy="10" r="8"/></g>
${inside(96, -13, 'rally-hops')}
<rect class="rally-glass" x="30" y="40" width="100" height="280" rx="12"/>
<path class="rally-shine" d="M42 62v74M42 288v16"/>
<path class="rally-print" d="M30 148h100v128H30z"/>
<image href="/p/img/logo.svg" x="58" y="154" width="44" height="44"/>
<rect class="rally-paper" x="38" y="206" width="84" height="58" rx="9"/>
${text ? `<text class="rally-ink" x="68" y="245" font-size="${text.length > 3 ? 25 : 30}">${text}</text>` : EVER}
<path class="rally-strike" pathLength="1" d="M43 243c12-3 32-9 50-14"/>
<text class="rally-ink rally-zero" x="109" y="249" font-size="38">0</text>
<rect class="rally-metal" x="24" y="34" width="112" height="15" rx="6"/>
<g class="rally-lid"><path class="rally-ring" d="M66 21c0-13 28-13 28 0"/><rect class="rally-metal" x="27" y="22" width="106" height="13" rx="6"/></g>
</svg>`;

///////////////////////////////////////////////////////////////////////////////
// The sounds, made on the spot (pock.ts)
///////////////////////////////////////////////////////////////////////////////
const OLD = {high: 300, low: 120, felt: 800, length: 0.14};
const YOUNGER = {high: 480, low: 190, felt: 1300, length: 0.15};
const TICK = {high: 2300, low: 1700, felt: 4200, length: 0.04};
const POP = {high: 240, low: 90, felt: 2600, length: 0.1};
const CLINK = {high: 3100, low: 2500, felt: 5200, length: 0.07};

/** The seconds left until something happens on the screen: a phone takes a moment to wake
 * its speaker up. */
const until = (when: number, openedAt: number): number =>
  still() ? 0 : Math.max(0, when - (performance.now() - openedAt) / 1000);

const lands =
  (sound: typeof OLD, openedAt: number): Sound =>
  (context, at) =>
    pockOn(context, at + until(LANDS, openedAt), sound);

/** The ring, the air that gets out, loud at once and gone, and the lid on the court. */
const psst =
  (openedAt: number): Sound =>
  (context, at) => {
    const start = at + until(OPENS, openedAt);
    const seconds = 0.6;
    const frames = Math.ceil(context.sampleRate * seconds);
    const buffer = context.createBuffer(1, frames, context.sampleRate);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < frames; i++) samples[i] = Math.random() * 2 - 1;
    const air = context.createBufferSource();
    air.buffer = buffer;
    const thin = context.createBiquadFilter();
    thin.type = 'bandpass';
    thin.Q.value = 0.6;
    thin.frequency.setValueAtTime(2200, start);
    thin.frequency.exponentialRampToValueAtTime(5200, start + 0.1);
    const gain = context.createGain();
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(0.9, start + 0.008);
    gain.gain.exponentialRampToValueAtTime(0.35, start + 0.1);
    gain.gain.exponentialRampToValueAtTime(0.05, start + 0.32);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + seconds);
    air.connect(thin).connect(gain).connect(context.destination);
    air.start(start);
    pockOn(context, start, POP);
    if (still()) return;
    pockOn(context, start - 0.1, TICK);
    pockOn(context, start + LID_LANDS, CLINK);
  };

///////////////////////////////////////////////////////////////////////////////
// From near
///////////////////////////////////////////////////////////////////////////////
const show = (mark: HTMLElement): void => {
  const {rally: look, surface, text = '', note} = mark.dataset;
  const isCan = look === 'new' || look === 'can';
  const box = document.createElement('dialog');
  box.className = `rally-box is-${look} ${surface}`;
  box.setAttribute('aria-label', text || '0');
  box.innerHTML = COURT + (isCan ? can(text) : ball(text));
  const openedAt = performance.now();
  box.addEventListener('click', (event) => {
    if (event.timeStamp - openedAt > TAP_GAP_MS) box.close();
  });

  let noted: Promise<unknown> = Promise.resolve();
  if (note) {
    delete mark.dataset.note;
    noted = window
      .fetch(note, {
        method: 'POST',
        credentials: 'same-origin',
        keepalive: true,
      })
      .catch(() => {
        mark.dataset.note = note; // offline: with the next tap
      });
  }
  box.addEventListener('close', () => {
    box.remove();
    // It isn't on the match any more.
    if (look === 'new') void noted.then(() => refresh());
  });
  pageSignal().addEventListener('abort', () => box.close());

  // Outside the <body>, like the potato of eggs.ts.
  document.documentElement.append(box);
  box.showModal();
  void (isCan
    ? play(psst(openedAt), 2500)
    : play(lands(look === 'old' ? OLD : YOUNGER, openedAt), 900));
};

export const initRally = (): void => {
  for (const mark of all('[data-rally]')) onTap(mark, () => show(mark));
};
