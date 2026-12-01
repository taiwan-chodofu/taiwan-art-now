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

test('partition preserves records and prioritizes actionable exhibitions', () => {
  const {partition} = require('../static/mylist-dates.js');
  const items = Object.freeze([
    Object.freeze({id:'old',dates:'2026.01.01 – 2026.02.01'}),
    Object.freeze({id:'unknown',dates:''}),
    Object.freeze({id:'future',dates:'2026.12.01 – 2027.01.01'}),
    Object.freeze({id:'later',dates:'2026.11.01 – 2026.12.10'}),
    Object.freeze({id:'today',dates:'2026.11.01 – 2026.11.29'}),
    Object.freeze({id:'permanent',dates:'常設展覽'}),
    Object.freeze({id:'recent',dates:'2026.11.01 – 2026.11.28'})
  ]);
  const result = partition(items, day(2026,11,29));
  assert.deepEqual(result.active.map(x=>x.id), ['today','later','future','permanent','unknown']);
  assert.deepEqual(result.ended.map(x=>x.id), ['recent','old']);
  assert.equal(result.active.length + result.ended.length, items.length);
  assert.equal(items[0].id,'old');
});
test('empty and large lists retain all entries', () => {
  const {partition} = require('../static/mylist-dates.js');
  assert.deepEqual(partition([], day(2026,11,29)), {active:[],ended:[]});
  const items = Array.from({length:1000}, (_,id)=>({id,dates:id%2?'2026.01.01 – 2026.02.01':'常設展覽'}));
  const result = partition(items,day(2026,11,29));
  assert.equal(result.active.length,500);
  assert.equal(result.ended.length,500);
});

test('Taiwan midnight, independent of device timezone', () => {
  const {taiwanDay} = require('../static/mylist-dates.js');
  assert.equal(taiwanDay(new Date('2026-11-29T15:59:59Z')), day(2026,11,29));
  assert.equal(taiwanDay(new Date('2026-11-29T16:00:00Z')), day(2026,11,30));
});
test('existing My Page nested record shape', () => {
  const {partition} = require('../static/mylist-dates.js');
  const record = Object.freeze({key:'museum__title',data:Object.freeze({dates:'2026.11.01 – 2026.11.28'}),type:'fav'});
  const result = partition([record], day(2026,11,29));
  assert.deepEqual(result.active,[]);
  assert.equal(result.ended[0],record);
});
