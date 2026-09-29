import assert from 'node:assert/strict';
import { test } from 'node:test';
import { aggregateGates } from '../packages/core/src/gates.ts';

const result = (gateId, status) => ({ gateId, status, summary: 'fixture', durationMs: 0, toolVersions: {} });

test('no executed gates cannot be accepted', () => {
  assert.notEqual(aggregateGates([]), 'pass');
});

test('an error prevents gate acceptance', () => {
  assert.equal(aggregateGates([result('G1', 'pass'), result('G2', 'error')]), 'fail');
});

test('a skipped required gate prevents acceptance', () => {
  assert.notEqual(aggregateGates([result('G1', 'pass'), result('G2', 'skipped')]), 'pass');
});

test('pending work remains pending', () => {
  assert.equal(aggregateGates([result('G1', 'pass'), result('G2', 'pending')]), 'pending');
});

test('successful nonempty gate set passes', () => {
  assert.equal(aggregateGates([result('G1', 'pass'), result('G2', 'pass')]), 'pass');
});
