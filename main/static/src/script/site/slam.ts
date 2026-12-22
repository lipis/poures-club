// Slam (control/slam.py): the countdown to the draw, the live draw room and
// the replay: the draw again, then the tournament match by match.
//
// The draw room asks the server for news every couple of seconds
// (/slam/<ref>/state/) and shows what it says: who holds the Draw button, and
// each name as it's drawn. Names that aren't drawn yet never reach the
// browser. The stage (the pot of names and the lines of the first round, or
// of the groups) is the same for the live draw and for the replay.
import {every, later, pageSignal} from '../common/page';

// What the server sends: /slam/<ref>/state/, the replay and its story.
interface Person {
  nick: string;
  avatar: string;
  seed: number;
}
type Step = [number, string][];
interface Draw {
  size: number;
  byes?: number[];
  groups?: number[];
  group_names?: string[];
  players?: Record<string, Person>;
  steps: Step[];
}
interface RoomState extends Draw {
  phase: 'before' | 'short' | 'waiting' | 'live' | 'done';
  now?: string;
  draw_at?: string;
  starts_at: string;
  next_at: string;
  viewers?: number;
  mine?: boolean;
  holder_name?: string;
  holder_avatar?: string;
  by?: string;
  auto?: boolean;
  locked?: boolean;
  revealed: number;
  total: number;
  count_from?: number;
}
interface Frame {
  boxes?: Record<string, string>;
  tables?: Record<string, string>;
  lit?: string[];
  avatar?: string;
  kicker?: string;
  day?: string;
  title?: string;
  note?: string;
}
interface Replay extends Draw {
  story?: string;
}
interface Card {
  avatar?: string;
  small?: string;
  title?: string;
  note?: string;
}

/** An element the template always has. */
const need = <T extends Element = HTMLElement>(
  root: ParentNode,
  selector: string,
): T => root.querySelector(selector) as T;

// The match whose result was just given, and where its box was on the screen.
let given: {id: string; top: number; path: string; at: number} | null = null;

export const initSlam = (): void => {
  const root = document.querySelector<HTMLElement>('[data-slam]');
  if (!root) return;
  // Answers that come back after the page was left start nothing new.
  const gone = pageSignal();

  const textsEl = document.getElementById('slam-texts');
  const texts: Record<string, string> = textsEl
    ? JSON.parse(textsEl.textContent || '{}')
    : {};
  const t = (key: string, vars?: Record<string, string | number>): string =>
    (texts[key] || '').replace(/\{(\w+)\}/g, (all, name: string) =>
      vars && name in vars ? String(vars[name]) : all,
    );
  const esc = (text: unknown): string => {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
  };
  const pad = (n: number): string => (n < 10 ? '0' : '') + n;

  // The stage ----------------------------------------------------------------
  const makeStage = (el: Element) => {
    const spot = need(el, '[data-stage-spot]');
    const pot = need(el, '[data-stage-pot]');
    const lines = need(el, '[data-stage-lines]');
    let built = '';
    let shown = 0;
    let data = {size: 0, steps: []} as Draw;

    const person = (id: string): Person =>
      data.players?.[id] || {nick: '?', avatar: '', seed: 0};
    const face = (id: string): string => {
      const p = person(id);
      return (
        `<img src="${esc(p.avatar)}" alt=""><span class="stage-name">${esc(p.nick)}</span>` +
        (p.seed
          ? `<span class="slam-seed" title="${esc(t('seed', {n: p.seed}))}">${p.seed}</span>`
          : '')
      );
    };
    const lineEl = (line: number) =>
      lines.querySelector<HTMLElement>(`[data-line="${line}"]`);
    const groups = () => data?.groups || [];
    const groupName = (group: number): string =>
      (data.group_names || [])[group] || '';

    const build = () => {
      const ids = Object.keys(data.players || {}).sort((a, b) =>
        person(a).nick.localeCompare(person(b).nick),
      );
      pot.innerHTML = ids
        .map(
          (id) =>
            `<span class="pot-chip" data-id="${esc(id)}">${face(id)}</span>`,
        )
        .join('');
      const row = (line: number, number: number): string => {
        const bye = (data.byes || []).indexOf(line) >= 0;
        return (
          `<div class="stage-line ${bye ? 'stage-bye' : 'stage-empty'}" data-line="${line}">` +
          `<span class="stage-no">${number}</span>` +
          `<span class="stage-slot">${bye ? esc(t('bye')) : ''}</span></div>`
        );
      };
      let html = '';
      if (groups().length) {
        // Groups: a card each, with a place for every player of the group.
        let line = 0;
        groups().forEach((size, group) => {
          html += `<li class="stage-match stage-group" data-group="${group}"><div class="stage-group-name">${esc(groupName(group))}</div>`;
          for (let place = 0; place < size; place++, line++)
            html += row(line, place + 1);
          html += '</li>';
        });
      } else {
        // A bracket: the two lines of every first-round match together.
        for (let match = 0; match < data.size / 2; match++) {
          html += `<li class="stage-match">${row(2 * match, 2 * match + 1)}${row(2 * match + 1, 2 * match + 2)}</li>`;
        }
      }
      lines.classList.toggle('stage-groups', groups().length > 0);
      lines.innerHTML = html;
      spot.innerHTML = '';
      shown = 0;
    };

    const reveal = (step: Step, animate: boolean): void => {
      lines
        .querySelectorAll<HTMLElement>('.stage-just')
        .forEach((old) => old.classList.remove('stage-just'));
      step.forEach((pair) => {
        const row = lineEl(pair[0]);
        if (!row) return;
        row.classList.remove('stage-empty');
        row.classList.add('stage-filled');
        if (animate) row.classList.add('stage-just');
        need(row, '.stage-slot').innerHTML = face(pair[1]);
        const chip = pot.querySelector<HTMLElement>(`[data-id="${pair[1]}"]`);
        if (chip) chip.classList.add('pot-gone');
      });
      if (step.length > 1) {
        spot.innerHTML =
          `<div class="spot spot-seeds${animate ? ' spot-in' : ''}"><small>${esc(t('seeds'))}</small>` +
          `<div class="spot-faces">${step.map((pair) => `<span class="spot-face">${face(pair[1])}</span>`).join('')}</div></div>`;
        return;
      }
      const line = step[0][0];
      const id = step[0][1];
      const p = person(id);
      let small = t('line', {n: line + 1});
      let note = t('waits');
      const rowEl = lineEl(line);
      const groupEl = rowEl?.closest<HTMLElement>('[data-group]');
      if (groupEl) {
        // Into a group: with everyone who is in it already.
        small = groupName(Number(groupEl.dataset.group));
        const names: string[] = [];
        groupEl
          .querySelectorAll<HTMLElement>('.stage-filled')
          .forEach((other) => {
            if (other !== rowEl)
              names.push(need(other, '.stage-name').textContent || '');
          });
        note = names.length ? t('versus', {name: names.join(', ')}) : '';
      } else {
        const across = line % 2 ? line - 1 : line + 1;
        const acrossEl = lineEl(across);
        if ((data.byes || []).indexOf(across) >= 0) note = t('bye');
        else if (acrossEl?.classList.contains('stage-filled')) {
          note = t('versus', {
            name: need(acrossEl, '.stage-name').textContent || '',
          });
        }
      }
      spot.innerHTML =
        `<div class="spot${animate ? ' spot-in' : ''}"><img src="${esc(p.avatar)}" alt="">` +
        `<div><small>${esc(small)}</small><b>${esc(p.nick)}</b><span>${esc(note)}</span></div></div>`;
    };

    return {
      // state: {size, byes, groups, group_names, players, steps}; steps are
      // the ones to show.
      show(state: Draw, animate: boolean): void {
        const signature = `${state.size}:${Object.keys(state.players || {}).length}:${(state.groups || []).join('-')}`;
        data = state;
        if (built !== signature || state.steps.length < shown) {
          build();
          built = signature;
        }
        while (shown < state.steps.length) {
          reveal(
            state.steps[shown],
            animate && shown === state.steps.length - 1,
          );
          shown += 1;
        }
      },
      say(text: string): void {
        spot.innerHTML = `<div class="spot spot-done spot-in"><b>${esc(text)}</b></div>`;
      },
      // A caption of the replay's second part: what just happened.
      card(what: Card): void {
        spot.innerHTML =
          '<div class="spot spot-in">' +
          (what.avatar ? `<img src="${esc(what.avatar)}" alt="">` : '') +
          `<div><small>${esc(what.small || '')}</small><b>${esc(what.title || '')}</b><span>${esc(what.note || '')}</span></div></div>`;
      },
    };
  };

  // Countdown before the draw --------------------------------------------------
  const countdown = root.querySelector<HTMLElement>('[data-countdown]');
  const room = root.querySelector<HTMLElement>('[data-room]');
  let startRoom = () => {};
  if (countdown) {
    const at = Date.parse(countdown.dataset.countdown || '');
    const unit = countdown.dataset;
    const tick = () => {
      const left = Math.floor((at - Date.now()) / 1000);
      if (left <= 0) {
        startRoom();
        return false;
      }
      const d = Math.floor(left / 86400);
      const h = Math.floor((left % 86400) / 3600);
      const m = Math.floor((left % 3600) / 60);
      const s = left % 60;
      const parts: string[] = [];
      if (d) parts.push(`<b>${d}</b>${esc(unit.d)}`);
      if (d || h) parts.push(`<b>${h}</b>${esc(unit.h)}`);
      parts.push(`<b>${pad(m)}</b>${esc(unit.m)}`);
      if (!d) parts.push(`<b>${pad(s)}</b>${esc(unit.s)}`);
      countdown.innerHTML = parts.join(' ');
      return true;
    };
    if (tick()) {
      const timer = every(() => {
        if (!tick()) clearInterval(timer);
      }, 1000);
    }
  }

  // The draw room ------------------------------------------------------------
  if (room) {
    const stage = makeStage(need(room, '[data-stage]'));
    const before = root.querySelector<HTMLElement>('[data-before-draw]');
    const waitBox = need(room, '[data-room-wait]');
    const liveBox = need(room, '[data-room-live]');
    const clock = need(room, '[data-room-clock]');
    const waitText = need(room, '[data-room-wait-text]');
    const holder = need(room, '[data-room-holder]');
    const press = need<HTMLButtonElement>(room, '[data-room-press]');
    const next = need<HTMLButtonElement>(room, '[data-room-next]');
    const nextIcon = next.querySelector<HTMLElement>('.bi');
    const auto = need(room, '[data-room-auto]');
    const count = need(room, '[data-room-count]');
    const countN = need(room, '[data-room-count-n]');
    const countText = need(room, '[data-room-count-text]');
    const countHint = need(room, '[data-room-count-hint]');
    const csrf = room.querySelector<HTMLInputElement>('input[name=csrf_token]');
    const drawAt = Date.parse(room.dataset.drawAt || '');
    let visitor = '';
    try {
      visitor =
        window.sessionStorage.getItem('slam-visitor') ||
        Math.random().toString(36).slice(2, 12);
      window.sessionStorage.setItem('slam-visitor', visitor);
    } catch (_e) {
      visitor = Math.random().toString(36).slice(2, 12);
    }
    let state: RoomState | null = null;
    let offset = 0; // server clock minus this device's clock
    let timer: number | undefined;
    let wasLive = false;
    const startedAt = Date.now();
    let freshAt = startedAt; // when the page was opened, or looked at again
    let fails = 0; // answers in a row that didn't come
    let busy = false;
    let reloading = false;
    let finishing = false;
    let asked = 0;
    const now = () => Date.now() + offset;
    const clockText = (seconds: number): string =>
      `${pad(Math.floor(seconds / 60))}:${pad(seconds % 60)}`;
    // The clocks run four times a second: a line is written only when it
    // changes, so that it is read out once.
    const write = (el: Element, text: string | number): void => {
      if (el.textContent !== String(text)) el.textContent = String(text);
    };

    const viewers = (n: number): void => {
      room
        .querySelectorAll<HTMLElement>('[data-room-viewers]')
        .forEach((el) => {
          el.textContent = n === 1 ? t('watching_one') : t('watching', {n});
        });
    };

    const reload = (delay: number): void => {
      if (reloading) return;
      reloading = true;
      later(() => window.location.reload(), delay);
    };

    // The draw is over. Whoever watched the last name come gets a moment
    // with it; then the Slam is on, and the page of the tournament follows.
    const finish = (sawLast: boolean): void => {
      if (finishing) return;
      finishing = true;
      const pause = sawLast ? 2200 : 0;
      later(() => stage.say(t('done')), pause);
      reload(pause + 3500);
    };

    const render = (): void => {
      if (!state) return;
      const phase = state.phase;
      // The draw was moved, or whoever runs the Slam started it early: the
      // fresh page has the new time everywhere.
      if (
        state.draw_at &&
        Math.abs(Date.parse(state.draw_at) - drawAt) > 1000
      ) {
        reload(0);
        return;
      }
      if (phase === 'before') return;
      if (phase === 'short') {
        // The page still shows the sign-up card: get the fresh one.
        if (countdown) reload(0);
        return;
      }
      room.hidden = false;
      if (before) before.hidden = true;
      viewers(state.viewers || 1);
      if (phase === 'waiting') {
        waitBox.hidden = false;
        liveBox.hidden = true;
        press.hidden = !state.mine;
        press.disabled = busy;
        holder.hidden = !state.holder_name || !!state.mine;
        if (state.holder_name) {
          need(holder, '[data-room-holder-name]').textContent =
            state.holder_name;
          need<HTMLImageElement>(holder, '[data-room-holder-avatar]').src =
            state.holder_avatar || '';
        }
        return;
      }
      if (phase === 'live' || phase === 'done') {
        const sawLast = wasLive;
        waitBox.hidden = true;
        liveBox.hidden = false;
        stage.show(state, wasLive);
        wasLive = true;
        need(room, '[data-room-progress]').textContent = t('of', {
          a: state.revealed,
          b: state.total,
        });
        // Who draws: the site while it draws alone, also when it took over
        // from whoever started the show.
        need(room, '[data-room-by]').textContent =
          phase === 'done'
            ? ''
            : state.by && !state.auto
              ? t('by', {name: state.by})
              : t('by_site');
        // One name left: it has one place to go to, so the button is locked
        // and the name comes by itself.
        const locked = phase === 'live' && !!state.locked;
        next.hidden = !(
          phase === 'live' &&
          state.mine &&
          state.revealed < state.total
        );
        next.disabled = busy || locked;
        next.classList.toggle('room-press-locked', locked);
        if (nextIcon)
          nextIcon.className = locked ? 'bi bi-lock-fill' : 'bi bi-shuffle';
        if (phase === 'done') {
          auto.hidden = true;
          count.hidden = true;
          finish(sawLast);
        }
      }
    };

    // The clocks, four times a second. Whenever the site is about to do
    // something by itself, the room counts down to it first.
    const second = (): void => {
      if (!state) return;
      const from = state.count_from || 30;
      if (state.phase === 'waiting') {
        const ms = Date.parse(state.starts_at) - now();
        const left = Math.max(0, Math.ceil(ms / 1000));
        write(clock, clockText(left));
        // The last seconds before the site starts the draw by itself.
        const soon = left <= from;
        clock.classList.toggle('room-clock-soon', soon);
        if (soon)
          write(waitText, state.mine ? t('yours_soon') : t('starts_soon'));
        else write(waitText, state.mine ? t('yours') : t('starts_alone'));
        if (ms <= 0) ask(true);
      } else if (state.phase === 'live') {
        const ms = Date.parse(state.next_at) - now();
        const left = Math.max(0, Math.ceil(ms / 1000));
        const more = state.revealed < state.total;
        // The big countdown: the last name on its way, or the site about to
        // take the draw over from whoever holds the button.
        const big = more && (!!state.locked || (!state.auto && left <= from));
        count.hidden = !big;
        if (big) {
          write(countN, left);
          count.classList.toggle('room-count-last', !!state.locked);
          write(countText, state.locked ? t('slam_soon') : t('takes_over'));
          countHint.hidden = !!state.locked || !state.mine;
          write(countHint, t('keep_going'));
        }
        // The small line: the site's own pace, or how long whoever holds
        // the button still has.
        const small = more && !big;
        auto.hidden = !small;
        if (small)
          write(
            auto,
            state.auto
              ? t('next_in', {s: left})
              : t('site_in', {time: clockText(left)}),
          );
        if (ms <= 0) ask(true);
      }
    };

    const apply = (data: RoomState): void => {
      state = data;
      if (data.now) offset = Date.parse(data.now) - Date.now();
      render();
      second();
    };

    // Long before the draw the page only asks so that it notices a new draw
    // time or an early start: every ten seconds while it's fresh, down to
    // every two minutes once it has been open for an hour.
    const far = () =>
      !!state && state.phase === 'before' && drawAt - now() > 90 * 1000;

    const wait = () => {
      if (reloading) return 0;
      if (!state) return 3000;
      if (far())
        return Math.min(Math.max((Date.now() - freshAt) / 30, 10000), 120000);
      if (state.phase === 'before')
        return Math.min(Math.max(drawAt - now(), 800), 5000);
      if (state.phase === 'waiting') return 2000;
      if (state.phase === 'live') return 1500;
      // Too few players: nothing happens until a new time is set. Look now
      // and then for half an hour, then leave it to the next visit.
      if (state.phase === 'short')
        return Date.now() - startedAt < 30 * 60 * 1000 ? 30000 : 0;
      return 0;
    };

    // A line that keeps failing is asked less and less, then left alone.
    const patience = () => Math.min(1 + fails, 8);

    const loop = () => {
      if (gone.aborted) return;
      clearTimeout(timer);
      const delay = fails > 30 ? 0 : wait() * patience();
      // Nobody is looking and nothing is due: it asks again when they're back.
      if (delay)
        timer = later(
          () => (document.hidden && far() ? loop() : ask(false)),
          delay,
        );
    };

    // soon: the clock says something is due, so ask now (at most once a second).
    const ask = (soon: boolean): void => {
      const stamp = Date.now();
      if (
        reloading ||
        fails > 30 ||
        (soon && stamp - asked < 1000 * patience())
      )
        return;
      asked = stamp;
      clearTimeout(timer);
      window
        .fetch(`${room.dataset.stateUrl}?v=${encodeURIComponent(visitor)}`, {
          credentials: 'same-origin',
          cache: 'no-store',
        })
        .then((response) => {
          // The Slam was deleted: the fresh page says so.
          if (response.status === 404) reload(0);
          return response.json();
        })
        .then((data) => {
          fails = 0;
          apply(data);
        })
        .catch(() => {
          fails += 1;
        })
        .then(loop);
    };

    const push = (button: HTMLButtonElement): void => {
      if (busy) return;
      busy = true;
      button.disabled = true;
      const body = new window.URLSearchParams();
      body.append('csrf_token', csrf ? csrf.value : '');
      if (state && state.revealed != null)
        body.append('revealed', String(state.revealed));
      window
        .fetch(room.dataset.pressUrl || '', {
          method: 'POST',
          credentials: 'same-origin',
          body,
        })
        .then((response) => response.json())
        .then((data) => {
          busy = false;
          apply(data);
        })
        .catch(() => {
          busy = false;
          button.disabled = false;
        })
        .then(loop);
    };
    press.addEventListener('click', () => push(press));
    next.addEventListener('click', () => push(next));

    // The countdown calls this at zero: the draw time has come, ask now.
    startRoom = () => ask(true);
    document.addEventListener(
      'visibilitychange',
      () => {
        if (document.hidden) return;
        freshAt = Date.now();
        ask(true);
      },
      {signal: pageSignal()},
    );
    // Asking starts with the page, also long before the draw: it may come
    // early.
    every(second, 250);
    ask(false);
  }

  // On a phone the rounds scroll sideways: open on the round that is being
  // played (your own match first), else on the first one that is still
  // waiting for its players, or on the last one once it's over.
  const settle = () => {
    root.querySelectorAll<HTMLElement>('[data-bracket]').forEach((rounds) => {
      if (rounds.scrollWidth <= rounds.clientWidth + 4) return;
      const box =
        rounds.querySelector<HTMLElement>(
          '.bm-mine.bm-pending, .bm-mine.bm-suspended',
        ) ||
        rounds.querySelector<HTMLElement>('.bm-pending, .bm-suspended') ||
        rounds.querySelector<HTMLElement>('.bm-waiting:not([hidden])') ||
        rounds.querySelector<HTMLElement>('.bracket-round:last-child .bm');
      const column = box?.closest<HTMLElement>('.bracket-round');
      if (column)
        rounds.scrollLeft = Math.max(
          0,
          column.offsetLeft - rounds.offsetLeft - 6,
        );
    });
  };
  settle();

  // A result given from a box of the bracket: the page comes back with that
  // box where it was on the screen, so the next result is at hand.
  if (
    given &&
    given.path === location.pathname &&
    Date.now() - given.at < 15000
  ) {
    const box = document.getElementById(given.id);
    if (box && !box.hidden)
      window.scrollBy({
        top: box.getBoundingClientRect().top - given.top,
        behavior: 'instant',
      });
  }
  given = null;
  root
    .querySelectorAll<HTMLFormElement>('dialog.ask-result form')
    .forEach((form) =>
      form.addEventListener('submit', () => {
        const box = document.getElementById(form.dataset.box || '');
        if (box)
          given = {
            id: box.id,
            top: box.getBoundingClientRect().top,
            path: location.pathname,
            at: Date.now(),
          };
      }),
    );

  // The poster of the draw. Share sends the picture itself where the phone
  // can share files, else the Slam's address (or copies it). The picture is
  // fetched when the box opens, so it is at hand when Share is pressed: a
  // share must start right with the tap.
  const shareButton = root.querySelector<HTMLElement>('[data-poster-share]');
  if (shareButton) {
    const {
      url = '',
      file = 'slam.png',
      title = '',
      page = '',
    } = shareButton.dataset;
    let picture: Promise<File | null> | null = null;
    const fetchPicture = (): Promise<File | null> => {
      picture ||= fetch(url, {signal: gone})
        .then((answer) => (answer.ok ? answer.blob() : null))
        .then((blob) =>
          blob ? new File([blob], file, {type: 'image/png'}) : null,
        )
        .catch(() => null);
      return picture;
    };
    root
      .querySelector('[data-poster-open]')
      ?.addEventListener('click', () => void fetchPicture());
    shareButton.addEventListener('click', () => {
      void fetchPicture()
        .then((found) => {
          if (found && navigator.canShare?.({files: [found]})) {
            return navigator.share({
              files: [found],
              title,
              text: `${title} ${page}`,
            });
          }
          if (navigator.share) return navigator.share({title, url: page});
          return navigator.clipboard?.writeText(page).then(() => {
            const label = shareButton.querySelector(
              '[data-poster-share-label]',
            );
            if (label) label.textContent = shareButton.dataset.copied || '';
          });
        })
        // Closing the share sheet is no error.
        .catch(() => undefined);
    });
  }

  // Replay: the draw again, then the tournament match by match ----------------
  // The draw plays on the stage. Then the page asks for the story
  // (/slam/<ref>/story/): the boxes as they were after the draw, and what
  // changed with every match and drop-out since. They are put in the page's
  // own boxes, one frame at a time; closing the replay puts the page back.
  const replayEl = document.getElementById('slam-replay');
  const replayBox = root.querySelector<HTMLElement>('[data-replay]');
  const area = root.querySelector<HTMLElement>('[data-bracket-area]');
  if (replayEl && replayBox && area) {
    const replay: Replay = JSON.parse(replayEl.textContent || '{}');
    const stage = makeStage(need(replayBox, '[data-stage]'));
    const progress = need(replayBox, '[data-replay-progress]');
    const skip = need(replayBox, '[data-replay-skip]');
    const original = area.innerHTML;
    let timer: number | undefined;
    let at = 0;
    let run = 0; // every start and stop is a new run: late answers of an old one do nothing
    let frames: Frame[] = [];
    let asking: Promise<Frame[] | null> | null = null;

    const stop = () => {
      clearInterval(timer);
      timer = undefined;
    };

    const restore = () => {
      replayBox.classList.remove('replay-story');
      if (area.innerHTML !== original) {
        area.innerHTML = original;
        settle();
      }
    };

    const story = (): Promise<Frame[] | null> => {
      if (!replay.story) return Promise.resolve(null);
      if (!asking) {
        asking = window
          .fetch(replay.story, {credentials: 'same-origin', cache: 'no-store'})
          .then((response) => {
            if (!response.ok) throw new Error(String(response.status));
            return response.json();
          })
          .then((data: {frames?: Frame[]}) => {
            frames = data.frames || [];
            return frames;
          })
          .catch(() => {
            asking = null;
            return null;
          });
      }
      return asking;
    };

    // Brings a box into view: its round inside a bracket that scrolls
    // sideways, and the page itself when the box is off the screen.
    const look = (box: HTMLElement): void => {
      const rounds = box.closest<HTMLElement>('[data-bracket]');
      const column = box.closest<HTMLElement>('.bracket-round');
      if (rounds && column && rounds.scrollWidth > rounds.clientWidth + 4) {
        rounds.scrollTo({
          left: Math.max(0, column.offsetLeft - rounds.offsetLeft - 6),
          behavior: 'smooth',
        });
      }
      const rect = box.getBoundingClientRect();
      const top = replayBox.getBoundingClientRect().bottom + 12;
      const bottom = window.innerHeight - 90;
      if (rect.top < top || rect.bottom > bottom) {
        window.scrollBy({top: rect.top - top - 24, behavior: 'smooth'});
      }
    };

    const put = (frame: Frame, light: boolean): void => {
      area
        .querySelectorAll<HTMLElement>('.bm-lit')
        .forEach((old) => old.classList.remove('bm-lit'));
      Object.keys(frame.boxes || {}).forEach((key) => {
        const box = document.getElementById(`m${key}`);
        if (box && frame.boxes) box.outerHTML = frame.boxes[key];
      });
      Object.keys(frame.tables || {}).forEach((group) => {
        const table = area.querySelector<HTMLElement>(
          `[data-group-table="${group}"]`,
        );
        if (table && frame.tables) table.outerHTML = frame.tables[group];
      });
      if (!light) return;
      let first: HTMLElement | null = null;
      (frame.lit || []).forEach((key) => {
        const box = document.getElementById(`m${key}`);
        if (!box) return;
        box.classList.add('bm-lit');
        first = first || box;
      });
      if (first) look(first);
    };

    const storyFrame = (mine: number): void => {
      if (mine !== run) return;
      const frame = frames[at];
      const total = frames.length - 1;
      put(frame, at > 0);
      progress.textContent = t('story_part', {a: at, b: total});
      if (at === 0) {
        root
          .querySelectorAll<HTMLElement>('[data-bracket]')
          .forEach((rounds) => {
            rounds.scrollLeft = 0;
          });
        stage.card({title: t('after_draw')});
      } else {
        stage.card({
          avatar: frame.avatar,
          small: [frame.kicker, frame.day].filter(Boolean).join(' · '),
          title: frame.title,
          note: frame.note,
        });
      }
      if (at >= total) {
        stop();
        // Still being played: say that this is where it stands.
        if (root.dataset.status !== 'finished') {
          later(() => {
            if (mine === run) stage.say(t('so_far'));
          }, 2600);
        }
        return;
      }
      at += 1;
    };

    const beginStory = (mine: number): void => {
      story().then((list) => {
        if (mine !== run || gone.aborted) return;
        if (!list?.length) {
          progress.textContent = t('story_failed');
          area.hidden = false;
          return;
        }
        skip.hidden = true;
        replayBox.classList.add('replay-story');
        area.hidden = false;
        at = 0;
        storyFrame(mine);
        if (list.length > 1) timer = every(() => storyFrame(mine), 2200);
      });
    };

    const drawFrame = (mine: number): void => {
      if (mine !== run) return;
      stage.show(
        {
          size: replay.size,
          byes: replay.byes,
          groups: replay.groups,
          group_names: replay.group_names,
          players: replay.players,
          steps: replay.steps.slice(0, at),
        },
        true,
      );
      progress.textContent = t(replay.story ? 'draw_part' : 'of', {
        a: at,
        b: replay.steps.length,
      });
      if (at >= replay.steps.length) {
        stop();
        // A look at the finished draw, then on to the matches.
        if (replay.story) later(() => mine === run && beginStory(mine), 1800);
        return;
      }
      at += 1;
    };

    const play = () => {
      run += 1;
      const mine = run;
      stop();
      restore();
      replayBox.hidden = false;
      area.hidden = true;
      skip.hidden = !replay.story;
      at = 0;
      drawFrame(mine);
      timer = every(() => drawFrame(mine), 1400);
      story(); // asked for early, to be here when the draw is through
    };

    const close = () => {
      run += 1;
      stop();
      restore();
      replayBox.hidden = true;
      area.hidden = false;
    };

    root
      .querySelectorAll<HTMLElement>('[data-replay-open]')
      .forEach((button) => {
        button.addEventListener('click', () => {
          play();
          replayBox.scrollIntoView({behavior: 'smooth', block: 'start'});
        });
      });
    replayBox
      .querySelector('[data-replay-again]')
      ?.addEventListener('click', play);
    replayBox
      .querySelector('[data-replay-close]')
      ?.addEventListener('click', close);
    skip.addEventListener('click', () => {
      run += 1;
      stop();
      beginStory(run);
    });
    if (window.location.hash === '#replay') play();
  }
};

// New Slam form: the prize split only matters when there's an entry fee.
export const initSlamForm = (): void => {
  const prize = document.querySelector<HTMLElement>('[data-slam-prize]');
  const form = prize?.closest('form');
  if (!prize || !form) return;
  const update = (): void => {
    const fee = form.querySelector<HTMLInputElement>('input[name=fee]:checked');
    prize.hidden = !fee || fee.value === '0';
  };
  form.addEventListener('change', update);
  update();
};
