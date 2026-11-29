const {test} = require('node:test');
const assert = require('node:assert/strict');
const {day, parse, classify} = require('../static/mylist-dates.js');
test('mixed separators and zero padding normalize', () => {
  assert.deepEqual(parse('2026/9/2 - 2026/11/29'), parse('2026.09.02 – 2026.11.29'));
});
test('inclusive opening and closing dates', () => {
  const s = '2026.11.29 – 2026.12.01';
  assert.equal(classify(s, day(2026,11,28)).status, 'upcoming');
  assert.equal(classify(s, day(2026,11,29)).status, 'ongoing');
  assert.equal(classify(s, day(2026,12,1)).daysLeft, 0);
  assert.equal(classify(s, day(2026,12,2)).status, 'ended');
});
test('invalid, reversed and unknown dates remain unknown', () => {
  for (const s of ['', '2026.02.30 – 2026.03.01', '2026.12.01 – 2026.11.01', 'TBA'])
    assert.equal(parse(s).kind, 'unknown');
  assert.equal(parse('常設展覽').kind, 'permanent');
});
test('leap days and year boundaries', () => {
  assert.equal(parse('2028.02.29 – 2028.03.01').kind, 'range');
  assert.equal(parse('2027.02.29 – 2027.03.01').kind, 'unknown');
  assert.equal(classify('2026.12.31 – 2027.01.01', day(2026,12,31)).daysLeft, 1);
});
