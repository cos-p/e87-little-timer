import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const {instance} = await WebAssembly.instantiate(await readFile(new URL('../preview/timer.wasm', import.meta.url)));
const t = instance.exports;
for (const [index, minutes] of [1,2,5,10,20].entries()) {
  t.lt_reset();
  assert.equal(t.lt_select(index), 1);
  assert.equal(t.lt_preset_minutes(index), minutes);
  t.lt_action(0xfffffff0);
  t.lt_tick((0xfffffff0 + minutes * 60000 - 1) >>> 0);
  assert.equal(t.lt_seconds_left(), 1);
  assert.equal(t.lt_phase_get(), 2);
  t.lt_tick((0xfffffff0 + minutes * 60000) >>> 0);
  assert.equal(t.lt_phase_get(), 4);
}
t.lt_reset(); t.lt_select(0); t.lt_action(0); t.lt_action(1000);
t.lt_tick(500000);
assert.equal(t.lt_remaining_ms(), 59000);
t.lt_hold_begin(500000); t.lt_tick(502000);
assert.equal(t.lt_phase_get(), 0);
console.log('PASS: actual browser WebAssembly, all presets across clock wrap, pause and cancellation');
