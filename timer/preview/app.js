const screen = document.querySelector('#screen');
const status = document.querySelector('#status');
const icons = [
  '<circle cx="12" cy="12" r="4"/><path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2"/>',
  '<path d="M12 21V10M12 15C1 15 2 4 2 4s11 0 10 11ZM12 12C12 3 22 2 22 2s1 10-10 10Z"/>',
  '<path d="M3 12s5-9 14-4l5-4v16l-5-4C8 21 3 12 3 12Z"/><circle cx="9" cy="11" r="1"/>',
  '<path d="M17 3A10 10 0 1 0 21 17 9 9 0 0 1 17 3Z"/>',
  '<path d="m12 2 3 6 7 1-5 5 1 8-6-4-6 4 1-8-5-5 7-1Z"/>'
];
const colors = ['#f5d181','#bdd9aa','#b6d9db','#c9bee1','#edb4a1'];
const rings = ['#c38b28','#78a359','#539da4','#9580b9','#cf8971'];
const names = ['Sun','Sprout','Fish','Moon','Star'];
const svg = (body, cls='') => `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
const smile = '<circle cx="8" cy="9" r="1" fill="currentColor"/><circle cx="16" cy="9" r="1" fill="currentColor"/><path d="M7 14q5 6 10 0"/>';
let core, rendered = '', rate = 1, logical = 0, wall = performance.now(), holding = false;

function now() {
  const t = performance.now();
  logical += (t - wall) * rate;
  wall = t;
  return Math.floor(logical) >>> 0;
}
function update() { core.lt_tick(now()); render(); }
function action() { core.lt_action(now()); holding = false; render(); }
function select(i) { core.lt_select(i); render(); }
function holdStart() { holding = !!core.lt_hold_begin(now()); render(); }
function holdEnd() { if (holding) core.lt_hold_end(now()); holding = false; render(); }
function bindHold(element, start, end) {
  element.addEventListener('pointerdown', e => { e.preventDefault(); element.setPointerCapture(e.pointerId); start(); });
  element.addEventListener('pointerup', end);
  element.addEventListener('pointercancel', end);
  element.addEventListener('lostpointercapture', end);
  element.addEventListener('keydown', e => { if ([' ', 'Enter'].includes(e.key)) { e.preventDefault(); e.stopPropagation(); if (!e.repeat) start(); } });
  element.addEventListener('keyup', e => { if ([' ', 'Enter'].includes(e.key)) { e.preventDefault(); e.stopPropagation(); end(); } });
  element.addEventListener('blur', end);
}
function render() {
  const phase = core.lt_phase_get(), idx = core.lt_selection();
  const key = `${phase}:${idx}`;
  if (key !== rendered) {
    rendered = key;
    screen.className = `screen ${['choose','ready','running','paused','finished'][phase]}`;
    screen.style.setProperty('--tile', colors[Math.max(0,idx)]);
    screen.style.setProperty('--ring', rings[Math.max(0,idx)]);
    if (phase === 0) {
      const positions = [[180,107],[271,174],[234,265],[126,265],[89,174]];
      screen.innerHTML = '<h2>Pick your time</h2>' + positions.map(([x,y],i) => `<button class="preset" data-index="${i}" style="left:${x}px;top:${y}px;--tile:${colors[i]}" aria-label="${core.lt_preset_minutes(i)} minutes, ${names[i]}">${svg(icons[i])}<span class="number">${core.lt_preset_minutes(i)}</span><span class="unit">min</span></button>`).join('');
      screen.querySelectorAll('.preset').forEach(b => b.addEventListener('click', () => select(Number(b.dataset.index))));
    } else if (phase === 1) {
      screen.innerHTML = `<h2>Ready?</h2><div class="big-icon">${svg(icons[idx])}</div><div class="duration">${core.lt_preset_minutes(idx)} <small>min</small></div><button class="primary" id="action">▶ &nbsp;Start</button><button class="secondary" id="back">Choose again</button>`;
    } else if (phase === 2 || phase === 3) {
      screen.innerHTML = `<svg class="track" viewBox="0 0 320 320" aria-hidden="true"><circle class="base" cx="160" cy="160" r="144"/><circle class="remaining" cx="160" cy="160" r="144"/></svg><h2>${phase === 2 ? 'Time is going' : 'Taking a break'}</h2>${svg(smile,'face')}<div class="time" aria-label="Time remaining"></div><button class="primary" id="action">${phase === 2 ? 'Ⅱ Pause' : '▶ Go'}</button><button class="secondary" id="cancel" aria-label="Hold for two seconds to cancel">Hold to finish</button>`;
      bindHold(screen.querySelector('#cancel'), holdStart, holdEnd);
    } else {
      screen.innerHTML = `<h2>All done!</h2><span class="confetti c1">✦</span><span class="confetti c2">✳</span>${svg(icons[4] + smile,'celebrate')}<div class="message">You did it.</div><button class="primary" id="action">✓ &nbsp;Again</button>`;
    }
    screen.querySelector('#action')?.addEventListener('click', action);
    screen.querySelector('#back')?.addEventListener('click', () => { core.lt_back(); render(); });
  }
  if (phase === 2 || phase === 3) {
    const secs = core.lt_seconds_left();
    screen.querySelector('.time').textContent = `${Math.floor(secs/60)}:${String(secs%60).padStart(2,'0')}`;
    // Arc length works for paused as well; a separate opacity indicates pause.
    const ring = screen.querySelector('.remaining');
    const remaining = 904.78 * core.lt_progress()/1000;
    const elapsed = 904.78 - remaining;
    ring.style.strokeDasharray = `${remaining} ${elapsed}`;
    // Move the START of the remaining arc clockwise from twelve o'clock.
    ring.style.strokeDashoffset = String(-elapsed);
    ring.style.opacity = phase === 3 ? '.45' : '1';
    screen.querySelector('#cancel').style.setProperty('--hold', `${core.lt_hold_progress()/10}%`);
  }
  status.textContent = `${['Choose a duration','Ready to start','Running','Paused','Finished'][phase]} · ${rate}× preview speed · shared C timer`;
}

try {
  const response = await fetch('timer.wasm');
  if (!response.ok) throw new Error('Timer build missing. Run make -C timer preview.');
  const wasm = await WebAssembly.instantiate(await response.arrayBuffer());
  core = wasm.instance.exports;
  core.lt_reset();
  document.querySelector('#speed').addEventListener('change', e => { now(); rate = Number(e.target.value); render(); });
  document.querySelector('#restart').addEventListener('click', () => { core.lt_reset(); holding=false; render(); });
  document.querySelector('#button-action').addEventListener('click', action);
  bindHold(document.querySelector('#button-next'), () => {
    if (core.lt_phase_get() < 2) { core.lt_next(); render(); }
    else if (core.lt_phase_get() === 4) { core.lt_action(now()); render(); }
    else holdStart();
  }, holdEnd);
  document.addEventListener('keydown', e => {
    if (e.target.matches('select,button')) return;
    if ([' ', 'ArrowRight','ArrowLeft','Escape'].includes(e.key)) e.preventDefault();
    if (e.repeat) return;
    if (e.key === ' ') action();
    if (e.key.startsWith('Arrow')) { core.lt_next(); render(); }
    if (e.key === 'Escape') { if (core.lt_phase_get() === 1) { core.lt_back(); render(); } else holdStart(); }
  });
  document.addEventListener('keyup', e => { if (e.key === 'Escape') holdEnd(); });
  window.addEventListener('blur', holdEnd);
  document.addEventListener('visibilitychange', () => { if(document.hidden) holdEnd(); });
  render();
  setInterval(update, 50);
} catch (error) {
  screen.innerHTML = '<p class="loading error"></p>';
  screen.querySelector('p').textContent = error.message;
  status.textContent = 'Preview could not start.';
}
