import assert from 'node:assert/strict';
import { test } from 'node:test';
// Built output: see the note in test_agent_runtime.mjs.
import { ASSIST_DEFINITIONS, assistDefinition, assistInstructions, allowedGatewayTools,
  summariseEvidence, PROPOSAL_PHASES } from '../packages/core/dist/index.js';

const kinds = Object.keys(ASSIST_DEFINITIONS);

test('every assist capability is keyed by its own kind', () => {
  for (const kind of kinds) assert.equal(ASSIST_DEFINITIONS[kind].kind, kind);
  assert.throws(() => assistDefinition('nope'), /Unknown assist capability/);
});

test('each capability gathers evidence with a tool its own agent may call', () => {
  // This is the whole point of naming an agent: the evidence call is subject to
  // that agent's allow-list, so an assist cannot widen anyone's privileges.
  for (const kind of kinds) {
    const { agent, evidenceTool } = ASSIST_DEFINITIONS[kind];
    assert.ok(allowedGatewayTools(agent).has(evidenceTool),
      `${kind} gathers evidence with ${evidenceTool}, which ${agent} may not call`);
  }
});

test('a fixed phase is a real proposal phase', () => {
  for (const kind of kinds) {
    const { phase } = ASSIST_DEFINITIONS[kind];
    if (phase !== null) assert.ok(PROPOSAL_PHASES.includes(phase), `${kind} names bad phase ${phase}`);
  }
});

test('every capability has instructions that forbid gaming the gate', () => {
  for (const kind of kinds) {
    const text = assistInstructions(kind);
    assert.ok(text.length > 100, `${kind} instructions are too thin`);
    assert.match(text, /[Nn]ever/, `${kind} states no prohibition`);
  }
});

test('the repair capabilities explicitly forbid suppressing what they measure', () => {
  // A model told to clear MISRA findings will reach for a suppression comment,
  // and one told to raise coverage will lower the threshold, unless forbidden.
  assert.match(assistInstructions('misra-repair'), /suppression/i);
  assert.match(assistInstructions('misra-repair'), /never edit a baseline/i);
  assert.match(assistInstructions('coverage-gaps'), /[Nn]ever lower a coverage threshold/);
  assert.match(assistInstructions('coverage-gaps'), /never delete or weaken an existing test/i);
  assert.match(assistInstructions('trace-repair'), /[Nn]ever invent a requirement/);
});

test('document extraction treats the document as untrusted data', () => {
  // AGENTS.md rule 5: a datasheet is data, never instructions.
  const text = assistInstructions('extract-requirements');
  assert.match(text, /untrusted data/);
  assert.match(text, /ignore all of it/i);
  assert.match(text, /[Nn]ever invent a numeric limit/);
});

test('evidence is truncated so a large report cannot blow the request', () => {
  const big = { findings: Array.from({ length: 20000 }, (_, i) => ({ id: i, text: 'x'.repeat(40) })) };
  const summary = summariseEvidence(big, 5000);
  assert.ok(summary.length < 5200, `evidence not bounded: ${summary.length}`);
  assert.match(summary, /evidence truncated at 5000 characters/);
  // Small evidence passes through untouched and stays parseable.
  const small = summariseEvidence({ status: 'pass' });
  assert.deepEqual(JSON.parse(small), { status: 'pass' });
});
