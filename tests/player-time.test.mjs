import assert from 'node:assert/strict';
import { test } from 'node:test';
import { formatPlayerTime, parsePlayerTime } from '../src/features/clips/application/playerTime.ts';

test('campos do corte preservam milissegundos e aceitam horas e vírgula decimal', () => {
  assert.equal(formatPlayerTime(1138556), '18:58.556');
  assert.equal(parsePlayerTime('18:58.556'), 1138556);
  assert.equal(parsePlayerTime('18:58,556'), 1138556);
  assert.equal(formatPlayerTime(3723004), '1:02:03.004');
  assert.equal(parsePlayerTime('1:02:03.004'), 3723004);
  for (const invalid of ['', '18:60', '-1:30', '1:99:00', '5abc']) assert.ok(Number.isNaN(parsePlayerTime(invalid)));
});
