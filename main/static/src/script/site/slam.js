// Slam (control/slam.py): the countdown to the draw, the live draw room and
// the replay of the draw.
//
// The draw room asks the server for news every couple of seconds
// (/slam/<ref>/state/) and shows what it says: who holds the Draw button, and
// each name as it's drawn. Names that aren't drawn yet never reach the
// browser. The stage (the pot of names and the lines of the first round) is
// the same for the live draw and for the replay.
window.initSlam = () => {
  const root = document.querySelector('[data-slam]');
  if (!root) return;

  const textsEl = document.getElementById('slam-texts');
  const texts = textsEl ? JSON.parse(textsEl.textContent) : {};
  const t = (key, vars) =>
    (texts[key] || '').replace(/\{(\w+)\}/g, (all, name) => (vars && name in vars ? vars[name] : all));
  const esc = (text) => {
    const div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
  };
  const pad = (n) => (n < 10 ? '0' : '') + n;

  // The stage ----------------------------------------------------------------
  const makeStage = (el) => {
    const spot = el.querySelector('[data-stage-spot]');
    const pot = el.querySelector('[data-stage-pot]');
    const lines = el.querySelector('[data-stage-lines]');
    let built = '';
    let shown = 0;
    let data = null;

    const person = (id) => (data.players && data.players[id]) || {nick: '?', avatar: '', seed: 0};
    const face = (id) => {
      const p = person(id);
      return (
        `<img src="${esc(p.avatar)}" alt=""><span class="stage-name">${esc(p.nick)}</span>` +
        (p.seed ? `<span class="slam-seed" title="${esc(t('seed', {n: p.seed}))}">${p.seed}</span>` : '')
      );
    };
    const lineEl = (line) => lines.querySelector(`[data-line="${line}"]`);

    const build = () => {
      const ids = Object.keys(data.players || {}).sort((a, b) =>
        person(a).nick.localeCompare(person(b).nick),
      );
      pot.innerHTML = ids.map((id) => `<span class="pot-chip" data-id="${esc(id)}">${face(id)}</span>`).join('');
      let html = '';
      for (let match = 0; match < data.size / 2; match++) {
        html += '<li class="stage-match">';
        [2 * match, 2 * match + 1].forEach((line) => {
          const bye = (data.byes || []).indexOf(line) >= 0;
          html +=
            `<div class="stage-line ${bye ? 'stage-bye' : 'stage-empty'}" data-line="${line}">` +
            `<span class="stage-no">${line + 1}</span>` +
            `<span class="stage-slot">${bye ? esc(t('bye')) : ''}</span></div>`;
        });
        html += '</li>';
      }
      lines.innerHTML = html;
      spot.innerHTML = '';
      shown = 0;
    };

    const reveal = (step, animate) => {
      lines.querySelectorAll('.stage-just').forEach((old) => old.classList.remove('stage-just'));
      step.forEach((pair) => {
        const row = lineEl(pair[0]);
        if (!row) return;
        row.classList.remove('stage-empty');
        row.classList.add('stage-filled');
        if (animate) row.classList.add('stage-just');
        row.querySelector('.stage-slot').innerHTML = face(pair[1]);
        const chip = pot.querySelector(`[data-id="${pair[1]}"]`);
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
      const across = line % 2 ? line - 1 : line + 1;
      const acrossEl = lineEl(across);
      let note = t('waits');
      if ((data.byes || []).indexOf(across) >= 0) note = t('bye');
      else if (acrossEl && acrossEl.classList.contains('stage-filled')) {
        note = t('versus', {name: acrossEl.querySelector('.stage-name').textContent});
      }
      const p = person(id);
      spot.innerHTML =
        `<div class="spot${animate ? ' spot-in' : ''}"><img src="${esc(p.avatar)}" alt="">` +
        `<div><small>${esc(t('line', {n: line + 1}))}</small><b>${esc(p.nick)}</b><span>${esc(note)}</span></div></div>`;
    };

    return {
      // state: {size, byes, players, steps}; steps are the ones to show.
      show(state, animate) {
        const signature = `${state.size}:${Object.keys(state.players || {}).length}`;
        data = state;
        if (built !== signature || state.steps.length < shown) {
          build();
          built = signature;
        }
        while (shown < state.steps.length) {
          reveal(state.steps[shown], animate && shown === state.steps.length - 1);
          shown += 1;
        }
      },
      say(text) {
        spot.innerHTML = `<div class="spot spot-done spot-in"><b>${esc(text)}</b></div>`;
      },
    };
  };

  // Countdown before the draw --------------------------------------------------
  const countdown = root.querySelector('[data-countdown]');
  const room = root.querySelector('[data-room]');
  let startRoom = () => {};
  if (countdown) {
    const at = Date.parse(countdown.dataset.countdown);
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
      const parts = [];
      if (d) parts.push(`<b>${d}</b>${esc(unit.d)}`);
      if (d || h) parts.push(`<b>${h}</b>${esc(unit.h)}`);
      parts.push(`<b>${pad(m)}</b>${esc(unit.m)}`);
      if (!d) parts.push(`<b>${pad(s)}</b>${esc(unit.s)}`);
      countdown.innerHTML = parts.join(' ');
      return true;
    };
    if (tick()) {
      const timer = setInterval(() => {
        if (!tick()) clearInterval(timer);
      }, 1000);
    }
  }

  // The draw room ------------------------------------------------------------
  if (room) {
    const stage = makeStage(room.querySelector('[data-stage]'));
    const before = root.querySelector('[data-before-draw]');
    const waitBox = room.querySelector('[data-room-wait]');
    const liveBox = room.querySelector('[data-room-live]');
    const clock = room.querySelector('[data-room-clock]');
    const waitText = room.querySelector('[data-room-wait-text]');
    const holder = room.querySelector('[data-room-holder]');
    const press = room.querySelector('[data-room-press]');
    const next = room.querySelector('[data-room-next]');
    const auto = room.querySelector('[data-room-auto]');
    const csrf = room.querySelector('input[name=csrf_token]');
    const drawAt = Date.parse(room.dataset.drawAt);
    let visitor = '';
    try {
      visitor = window.sessionStorage.getItem('slam-visitor') || Math.random().toString(36).slice(2, 12);
      window.sessionStorage.setItem('slam-visitor', visitor);
    } catch (e) {
      visitor = Math.random().toString(36).slice(2, 12);
    }
    let state = null;
    let offset = 0; // server clock minus this device's clock
    let timer = null;
    let wasLive = false;
    let started = false;
    let startedAt = 0;
    let fails = 0; // answers in a row that didn't come
    let busy = false;
    let reloading = false;
    let asked = 0;
    const now = () => Date.now() + offset;

    const viewers = (n) => {
      room.querySelectorAll('[data-room-viewers]').forEach((el) => {
        el.textContent = n === 1 ? t('watching_one') : t('watching', {n});
      });
    };

    const reload = (delay) => {
      if (reloading) return;
      reloading = true;
      setTimeout(() => window.location.reload(), delay);
    };

    const render = () => {
      const phase = state.phase;
      if (phase === 'before') {
        // The draw was moved: the fresh page counts down to the new time.
        if (state.draw_at && Math.abs(Date.parse(state.draw_at) - drawAt) > 1000) reload(0);
        return;
      }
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
          holder.querySelector('[data-room-holder-name]').textContent = state.holder_name;
          holder.querySelector('[data-room-holder-avatar]').src = state.holder_avatar || '';
        }
        waitText.textContent = state.mine ? t('yours') : t('starts_alone');
        return;
      }
      if (phase === 'live' || phase === 'done') {
        waitBox.hidden = true;
        liveBox.hidden = false;
        stage.show(state, wasLive);
        wasLive = true;
        room.querySelector('[data-room-progress]').textContent = t('of', {a: state.revealed, b: state.total});
        room.querySelector('[data-room-by]').textContent = phase === 'done' ? '' : state.by ? t('by', {name: state.by}) : t('by_site');
        next.hidden = !(phase === 'live' && state.mine && state.revealed < state.total);
        next.disabled = busy;
        if (phase === 'done') {
          auto.hidden = true;
          stage.say(t('done'));
          reload(3500);
        }
      }
    };

    const second = () => {
      if (!state) return;
      if (state.phase === 'waiting') {
        const left = Math.max(0, Math.round((Date.parse(state.starts_at) - now()) / 1000));
        clock.textContent = `${pad(Math.floor(left / 60))}:${pad(left % 60)}`;
        if (left <= 0) ask(true);
      } else if (state.phase === 'live') {
        const left = Math.round((Date.parse(state.next_at) - now()) / 1000);
        // Whoever holds the button sees the patience running out; everyone
        // sees it once the site is drawing alone.
        const show = left >= 0 && (state.auto || left <= 20);
        auto.hidden = !show;
        if (show) auto.textContent = t('next_in', {s: left});
        if (left <= 0) ask(true);
      }
    };

    const apply = (data) => {
      state = data;
      if (data.now) offset = Date.parse(data.now) - Date.now();
      render();
      second();
    };

    const wait = () => {
      if (reloading) return 0;
      if (!state) return 3000;
      if (state.phase === 'before') return Math.min(Math.max(drawAt - now(), 800), 5000);
      if (state.phase === 'waiting') return 2000;
      if (state.phase === 'live') return 1500;
      // Too few players: nothing happens until a new time is set. Look now
      // and then for half an hour, then leave it to the next visit.
      if (state.phase === 'short') return Date.now() - startedAt < 30 * 60 * 1000 ? 30000 : 0;
      return 0;
    };

    // A line that keeps failing is asked less and less, then left alone.
    const patience = () => Math.min(1 + fails, 8);

    const loop = () => {
      clearTimeout(timer);
      const delay = fails > 30 ? 0 : wait() * patience();
      if (delay) timer = setTimeout(() => ask(false), delay);
    };

    // soon: the clock says something is due, so ask now (at most once a second).
    const ask = (soon) => {
      const stamp = Date.now();
      if (reloading || fails > 30 || (soon && stamp - asked < 1000 * patience())) return;
      asked = stamp;
      clearTimeout(timer);
      window
        .fetch(`${room.dataset.stateUrl}?v=${encodeURIComponent(visitor)}`, {credentials: 'same-origin', cache: 'no-store'})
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

    const push = (button) => {
      if (busy) return;
      busy = true;
      button.disabled = true;
      const body = new window.URLSearchParams();
      body.append('csrf_token', csrf ? csrf.value : '');
      if (state && state.revealed != null) body.append('revealed', state.revealed);
      window
        .fetch(room.dataset.pressUrl, {method: 'POST', credentials: 'same-origin', body})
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

    startRoom = () => {
      if (started) return;
      started = true;
      startedAt = Date.now();
      setInterval(second, 250);
      ask(false);
    };
    // Open already, or about to: start asking. Otherwise the countdown does.
    if (root.dataset.status === 'draw' || drawAt - Date.now() < 90 * 1000) {
      startRoom();
    } else if (!countdown) {
      setTimeout(startRoom, Math.min(drawAt - Date.now() - 60 * 1000, 2147483647));
    }
  }

  // A demo's "pretend result" button opens the tools of that match.
  root.querySelectorAll('[data-open-tools]').forEach((link) => {
    link.addEventListener('click', () => {
      const box = document.getElementById(link.getAttribute('href').slice(1));
      const tools = box && box.querySelector('.bm-tools');
      if (tools) tools.open = true;
    });
  });

  // On a phone the rounds scroll sideways: open on the round that is being
  // played (your own match first), or on the final once it's over.
  const rounds = root.querySelector('[data-bracket]');
  if (rounds && rounds.scrollWidth > rounds.clientWidth + 4) {
    const box =
      rounds.querySelector('.bm-mine.bm-pending, .bm-mine.bm-suspended') ||
      rounds.querySelector('.bm-pending, .bm-suspended') ||
      rounds.querySelector('.bracket-round:last-child .bm');
    const column = box && box.closest('.bracket-round');
    if (column) rounds.scrollLeft = Math.max(0, column.offsetLeft - rounds.offsetLeft - 6);
  }

  // Replay of the draw -----------------------------------------------------------
  const replayEl = document.getElementById('slam-replay');
  const replayBox = root.querySelector('[data-replay]');
  if (replayEl && replayBox) {
    const replay = JSON.parse(replayEl.textContent);
    const stage = makeStage(replayBox.querySelector('[data-stage]'));
    const progress = replayBox.querySelector('[data-replay-progress]');
    const bracket = root.querySelector('[data-bracket]');
    let timer = null;
    let at = 0;
    const frame = () => {
      stage.show({size: replay.size, byes: replay.byes, players: replay.players, steps: replay.steps.slice(0, at)}, true);
      progress.textContent = t('of', {a: at, b: replay.steps.length});
      if (at >= replay.steps.length) {
        clearInterval(timer);
        timer = null;
        return;
      }
      at += 1;
    };
    const play = () => {
      clearInterval(timer);
      at = 0;
      frame();
      timer = setInterval(frame, 1400);
    };
    const close = () => {
      clearInterval(timer);
      replayBox.hidden = true;
      if (bracket) bracket.hidden = false;
    };
    root.querySelectorAll('[data-replay-open]').forEach((button) => {
      button.addEventListener('click', () => {
        replayBox.hidden = false;
        if (bracket) bracket.hidden = true;
        play();
        replayBox.scrollIntoView({behavior: 'smooth', block: 'start'});
      });
    });
    replayBox.querySelector('[data-replay-again]').addEventListener('click', play);
    replayBox.querySelector('[data-replay-close]').addEventListener('click', close);
    if (window.location.hash === '#replay') {
      replayBox.hidden = false;
      if (bracket) bracket.hidden = true;
      play();
    }
  }
};

// New Slam form: the prize split only matters when there's an entry fee.
window.initSlamForm = () => {
  const prize = document.querySelector('[data-slam-prize]');
  if (!prize) return;
  const form = prize.closest('form');
  const update = () => {
    const fee = form.querySelector('input[name=fee]:checked');
    prize.hidden = !fee || fee.value === '0';
  };
  form.addEventListener('change', update);
  update();
};
