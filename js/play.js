// Wildbound site: what the visitor can try. The page owns the state; js/scenes.js only draws it.
import { PLAN, PIECES, nextSpot, cost } from './house-plan.js';

const $ = (q, r = document) => r.querySelector(q), $$ = (q, r = document) => [...r.querySelectorAll(q)];
const reduce = matchMedia('(prefers-reduced-motion: reduce)');
const plural = (n, a, b, c) => { const t = n % 100, u = n % 10; return t > 10 && t < 20 ? c : u === 1 ? a : u > 1 && u < 5 ? b : c; };

// ---------------------------------------------------------------- the five gauges
{
  const val = { food: 72, water: 64, warm: 80, stamina: 100, wet: 10 };
  const acts = {
    run: { stamina: -35, water: -8, food: -4, warm: 4 },
    rain: { wet: 45, warm: -22 },
    fire: { wet: -45, warm: 26, stamina: 30 },
    eat: { food: 30 },
    drink: { water: 35 },
  };
  const camp = $('[data-3d="camp"]');
  const rows = Object.fromEntries($$('[data-gauge]').map((li) => [li.dataset.gauge, li]));
  for (const b of $$('[data-act]')) b.addEventListener('click', () => {
    const d = { ...acts[b.dataset.act] };
    if (b.dataset.act === 'run' && val.stamina <= 0) { d.water = d.food = d.warm = 0; }
    for (const [k, n] of Object.entries(d)) {
      val[k] = Math.max(0, Math.min(100, val[k] + n));
      const li = rows[k];
      $('i', li).style.setProperty('--v', val[k]);
      $('output', li).textContent = val[k];
      li.classList.toggle('is-low', k === 'wet' ? val[k] >= 80 : val[k] <= 20);
      li.dataset.move = n > 0 ? 'up' : 'down';
      clearTimeout(li.wbT); li.wbT = setTimeout(() => delete li.dataset.move, 700);
    }
    if (b.dataset.act === 'rain') camp.dispatchEvent(new Event('wb:rain'));
    if (b.dataset.act === 'fire') camp.dispatchEvent(new Event('wb:fire'));
  });
}

// ---------------------------------------------------------------- the biomes
{
  const sec = $('#world'), view = $('[data-3d="world"]'), btns = $$('[data-biome-btn]');
  for (const b of btns) b.addEventListener('click', () => {
    const k = b.dataset.biomeBtn;
    sec.dataset.biome = view.dataset.biome = k;
    btns.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    $$('[data-biome-panel]').forEach((p) => { p.hidden = p.dataset.biomePanel !== k; });
  });
}

// ---------------------------------------------------------------- the house
{
  const view = $('[data-3d="build"]'), msg = $('[data-build-msg]'), door = $('[data-build="door"]');
  const pieces = $$('[data-piece-btn]'), placed = view.wbPlaced = new Set();
  let auto = 0, touched = false, open = false;
  const say = (t, bad) => { msg.textContent = t; msg.classList.toggle('is-bad', !!bad); };
  const total = () => {
    const c = cost(placed);
    return c.wood ? `Потрачено: ${c.wood} ${plural(c.wood, 'бревно', 'бревна', 'брёвен')}${c.stick ? ` и ${c.stick} ${plural(c.stick, 'палка', 'палки', 'палок')}` : ''}` : 'Ещё ничего не построено';
  };
  const setDoor = (v) => { open = v; door.textContent = v ? 'Закрыть дверь' : 'Открыть дверь'; view.dispatchEvent(new CustomEvent('wb:door', { detail: v })); };
  const draw = (text, bad) => {
    for (const b of pieces) b.classList.toggle('is-done', !PLAN.some((p) => p.kind === b.dataset.pieceBtn && !placed.has(p.i)));
    const hasDoor = placed.has(PLAN.find((p) => p.kind === 'Door').i);
    door.hidden = !hasDoor;
    if (!hasDoor && open) setDoor(false);
    say(text || total(), bad);
    view.dispatchEvent(new Event('wb:build'));
  };
  const ghost = (spot) => view.dispatchEvent(new CustomEvent('wb:ghost', { detail: spot || null }));
  const stop = () => { clearInterval(auto); auto = 0; };
  const run = (step) => { stop(); ghost(); if (reduce.matches) { while (step()); return; } auto = setInterval(() => { if (!step()) stop(); }, 170); };
  const buildAll = () => run(() => { const p = PLAN.find((x) => !placed.has(x.i)); if (p) { placed.add(p.i); draw(); } return !!p; });

  for (const b of pieces) {
    const kind = b.dataset.pieceBtn;
    b.addEventListener('click', () => {
      touched = true; stop();
      const { spot, why } = nextSpot(kind, placed);
      if (!spot) { draw(why, true); return; }
      placed.add(spot.i);
      const c = PIECES[kind];
      draw(`−${c.wood} ${plural(c.wood, 'бревно', 'бревна', 'брёвен')}${c.stick ? `, −${c.stick} ${plural(c.stick, 'палка', 'палки', 'палок')}` : ''}. ${total()}`);
      ghost(b.matches(':hover') ? nextSpot(kind, placed).spot : null);
    });
    b.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse' && !auto) ghost(nextSpot(kind, placed).spot); });
    b.addEventListener('pointerleave', () => ghost());
    b.addEventListener('focus', () => { if (b.matches(':focus-visible')) ghost(nextSpot(kind, placed).spot); });
    b.addEventListener('blur', () => ghost());
  }
  $('[data-build="all"]').addEventListener('click', () => { touched = true; buildAll(); });
  $('[data-build="clear"]').addEventListener('click', () => {
    touched = true;
    run(() => { const p = [...PLAN].reverse().find((x) => placed.has(x.i)); if (p) { placed.delete(p.i); draw(); } return placed.size > 0; });
  });
  door.addEventListener('click', () => { touched = true; setDoor(!open); });

  // the house builds itself once, when the visitor first reaches it
  const io = new IntersectionObserver(([e]) => {
    if (!e.isIntersecting) return;
    io.disconnect();
    const go = () => { if (!touched) buildAll(); };
    if (view.hasAttribute('data-3d-ready')) return go();
    const mo = new MutationObserver(() => { if (view.hasAttribute('data-3d-ready')) { mo.disconnect(); go(); } });
    mo.observe(view, { attributes: true });
  }, { threshold: 0.35 });
  io.observe(view);
}

// ---------------------------------------------------------------- the torch: a light that follows the pointer
{
  const sec = $('#night');
  let x = 34.5, y = 46, tx = x, ty = y, raf = 0, t0 = 0;
  const step = (t) => {
    raf = 0;
    x += (tx - x) * 0.12; y += (ty - y) * 0.12;
    sec.style.setProperty('--tx', x.toFixed(2) + '%');
    sec.style.setProperty('--ty', y.toFixed(2) + '%');
    if (Math.abs(tx - x) + Math.abs(ty - y) > 0.05) raf = requestAnimationFrame(step);
  };
  const kick = () => { if (!raf) raf = requestAnimationFrame(step); };
  sec.addEventListener('pointermove', (e) => {
    const r = sec.getBoundingClientRect();
    tx = ((e.clientX - r.left) / r.width) * 100; ty = ((e.clientY - r.top) / r.height) * 100;
    kick();
  });
  sec.addEventListener('pointerleave', () => { tx = 34.5; ty = 46; kick(); });
}

// ---------------------------------------------------------------- fishing: cast, wait, strike within 1.4 s
{
  const view = $('[data-3d="fish"]'), btn = $('[data-fish-btn]'), msg = $('[data-fish-msg]'), steps = $$('#fishing [data-step]');
  let state = 'caught', timer = 0, caught = 0;
  const mark = (n) => steps.forEach((li) => li.classList.toggle('is-now', Number(li.dataset.step) === n));
  const set = (s, label, text, step) => { state = s; view.dataset.fish = s; btn.textContent = label; msg.textContent = text; mark(step); msg.classList.toggle('is-bite', s === 'bite'); btn.classList.toggle('is-bite', s === 'bite'); };
  btn.addEventListener('click', () => {
    clearTimeout(timer);
    if (state === 'wait') return set('lost', 'Закинуть ещё раз', 'Рано! Рыба испугалась.', 4);
    if (state === 'bite') {
      caught++;
      return set('caught', 'Закинуть ещё раз', `Поймал! Рыбы в рюкзаке: ${caught}. Теперь её можно пожарить.`, 5);
    }
    set('wait', 'Подсечь', 'Жди. Поплавок должен нырнуть.', 3);
    timer = setTimeout(() => {
      set('bite', 'Подсечь!', 'Клюёт!', 4);
      timer = setTimeout(() => set('lost', 'Закинуть ещё раз', 'Поздно, рыба сорвалась.', 4), 1400);
    }, 2600 + Math.random() * 3200);
  });
}
