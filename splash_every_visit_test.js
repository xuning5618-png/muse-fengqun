const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const root = __dirname;
const splashPath = path.join(root, 'frontend', 'js', 'splash.js');
const indexPath = path.join(root, 'frontend', 'index.html');
const code = fs.readFileSync(splashPath, 'utf8');
const index = fs.readFileSync(indexPath, 'utf8');
assert(!code.includes('sessionStorage'), 'sessionStorage gate must be removed');
assert(!code.includes('splashPlayed'), 'splashPlayed gate must be removed');
assert(index.includes('js/splash.js?v=3-everyvisit'), 'cache version must be bumped');

let storageAccesses = 0;
const sessionStorage = {
  getItem() { storageAccesses++; return '1'; },
  setItem() { storageAccesses++; },
};

class El {
  constructor(id) {
    this.id = id;
    this.dataset = {};
    this.style = {};
    this.listeners = {};
    this.parentNode = {
      removeChild: (child) => { child.removed = true; child.parentNode = null; },
    };
    this.removed = false;
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  emit(type, event = {}) { for (const fn of this.listeners[type] || []) fn(event); }
}
class Video extends El {
  constructor() { super('splashVideo'); this.duration = 7; this.playCount = 0; }
  play() { this.playCount++; return Promise.resolve(); }
}

function visit() {
  const ov = new El('splashOverlay');
  const v = new Video();
  const skip = new El('splashSkip');
  const els = { splashOverlay: ov, splashVideo: v, splashSkip: skip };
  const timers = [];
  const fakeSetTimeout = (fn, ms) => { timers.push({ fn, ms }); return timers.length; };
  const context = vm.createContext({
    document: { getElementById: (id) => els[id] || null },
    sessionStorage,
    setTimeout: fakeSetTimeout,
    console,
  });
  vm.runInContext(code, context, { filename: splashPath });
  return { ov, v, skip, timers };
}
function runTimer(timers, ms) {
  const timer = timers.find((t) => t.ms === ms);
  assert(timer, `timer ${ms}ms must exist`);
  timer.fn();
}

// Two consecutive visits in the same browser session: both must play.
const first = visit();
const second = visit();
assert.strictEqual(first.v.playCount, 1, 'first visit plays');
assert.strictEqual(second.v.playCount, 1, 'second visit in same session plays again');
assert.strictEqual(first.ov.removed, false, 'first overlay stays until ended/skip');
assert.strictEqual(second.ov.removed, false, 'second overlay stays until ended/skip');
assert.strictEqual(storageAccesses, 0, 'sessionStorage must not be consulted');

// Ended: fade out, disable pointer events, then remove.
first.v.emit('loadedmetadata');
assert(first.timers.some((t) => t.ms === 8000), 'metadata/absolute fallback capped at 8s');
first.v.emit('ended');
assert.strictEqual(first.ov.style.opacity, '0');
assert.strictEqual(first.ov.style.pointerEvents, 'none');
runTimer(first.timers, 650);
assert.strictEqual(first.ov.removed, true, 'ended removes overlay after fade');

// Skip button.
let stopped = false;
second.skip.emit('click', { stopPropagation() { stopped = true; } });
assert.strictEqual(stopped, true);
assert.strictEqual(second.ov.style.opacity, '0');
runTimer(second.timers, 650);
assert.strictEqual(second.ov.removed, true, 'skip removes overlay after fade');

// Overlay click.
const third = visit();
third.ov.emit('click');
assert.strictEqual(third.ov.style.opacity, '0');
runTimer(third.timers, 650);
assert.strictEqual(third.ov.removed, true, 'overlay click skips');

// Absolute timeout fallback.
const fourth = visit();
runTimer(fourth.timers, 8000);
assert.strictEqual(fourth.ov.style.opacity, '0');
runTimer(fourth.timers, 650);
assert.strictEqual(fourth.ov.removed, true, 'timeout fallback removes overlay');

// Video error fallback.
const fifth = visit();
fifth.v.emit('error');
assert.strictEqual(fifth.ov.style.opacity, '0');
runTimer(fifth.timers, 650);
assert.strictEqual(fifth.ov.removed, true, 'error fallback removes overlay');

console.log('PASS 2 same-session visits both play; ended/skip/click/timeout/error all exit; sessionStorage accesses=0');
