import assert from 'node:assert/strict';
import { test } from 'node:test';
// Imported from the build output, not src/: agent-runtime.ts has relative
// imports that Node's ESM loader cannot resolve extensionless from raw .ts.
// Run `pnpm --filter @esd-ai/core run build` before this suite.
import { AGENT_BINDINGS, AGENT_DEFINITIONS, agentForCommand, allowedGatewayTools,
  assertToolAllowed, attemptBudget, bindingFor, definitionFor, escalationSummary,
  gatewayToolName, PROPOSAL_PHASES } from '../packages/core/dist/index.js';

const agentIds = Object.keys(AGENT_DEFINITIONS);

test('every declared agent has a binding, so none is silently unrunnable', () => {
  assert.deepEqual(Object.keys(AGENT_BINDINGS).sort(), agentIds.sort());
});

test('tool references translate to the names the gateway actually publishes', () => {
  // AGENT_DEFINITIONS say "esd-mcp-reqs:parse_needs"; the gateway publishes
  // "reqs__parse_needs". Without this the allow-list could never match a call.
  assert.equal(gatewayToolName('esd-mcp-reqs:parse_needs'), 'reqs__parse_needs');
  assert.equal(gatewayToolName('esd-mcp-hil:flash_and_test'), 'hil__flash_and_test');
  for (const bad of ['reqs:parse_needs', 'esd-mcp-reqs.parse_needs', 'esd-mcp-reqs:', '']) {
    assert.throws(() => gatewayToolName(bad), /Malformed MCP tool reference/);
  }
});

test('every agent tool reference is well formed', () => {
  for (const id of agentIds) {
    assert.ok(allowedGatewayTools(id).size > 0, `${id} has no tools`);
  }
});

test('an agent is refused any tool outside its allow-list', () => {
  // The trace auditor is read-only; letting it flash hardware would be a
  // privilege escalation, and the tool name can come from model output.
  assert.throws(() => assertToolAllowed('trace-auditor', 'hil__flash_and_test'),
    /not permitted to call hil__flash_and_test/);
  assert.throws(() => assertToolAllowed('unit-tester', 'build__clean'), /not permitted/);
  assert.throws(() => assertToolAllowed('reviewer', 'pipeline__stage_changes'), /not permitted/);
  // ...and is allowed the ones it declares.
  assert.doesNotThrow(() => assertToolAllowed('trace-auditor', 'trace__gap_report'));
  assert.doesNotThrow(() => assertToolAllowed('qualifier', 'hil__flash_and_test'));
});

test('read-only agents cannot reach any tool that mutates the workspace', () => {
  for (const id of agentIds) {
    if (bindingFor(id).output === 'proposal') continue;
    for (const tool of allowedGatewayTools(id)) {
      assert.ok(!/stage_changes|create_need|link_needs|clean/.test(tool),
        `${id} is read-only but may call ${tool}`);
    }
  }
});

test('proposal agents bind to a real phase and read-only agents bind to none', () => {
  for (const id of agentIds) {
    const binding = bindingFor(id);
    if (binding.output === 'proposal') {
      assert.ok(PROPOSAL_PHASES.includes(binding.phase),
        `${id} binds to unknown phase ${binding.phase}`);
    } else {
      assert.equal(binding.phase, undefined, `${id} is ${binding.output} but names a phase`);
    }
  }
});

test('each V-model proposal phase is owned by exactly one agent', () => {
  const owners = new Map();
  for (const id of agentIds) {
    const { phase } = bindingFor(id);
    if (!phase) continue;
    assert.equal(owners.get(phase), undefined, `${phase} claimed by ${owners.get(phase)} and ${id}`);
    owners.set(phase, id);
  }
  assert.deepEqual([...owners.keys()].sort(), [...PROPOSAL_PHASES].sort());
});

test('retry budgets stay within the limit AGENTS.md sets', () => {
  for (const id of agentIds) {
    const budget = attemptBudget(id);
    assert.ok(budget >= 1 && budget <= 5, `${id} budget ${budget} is out of range`);
  }
});

test('commands resolve to agents and are unique', () => {
  const seen = new Set();
  for (const id of agentIds) {
    const { command } = definitionFor(id);
    assert.equal(seen.has(command), false, `${command} is claimed twice`);
    seen.add(command);
    assert.equal(agentForCommand(command), id);
    assert.equal(agentForCommand(command.slice(1)), id);
  }
  assert.throws(() => agentForCommand('/nope'), /No agent handles/);
});

test('escalation names the unresolved gates a human has to look at', () => {
  const summary = escalationSummary('coder', 5, {
    G1: { status: 'pass', summary: 'built' },
    G2: { status: 'fail', summary: '30 new findings' },
  });
  assert.match(summary, /escalating to a human reviewer/);
  assert.match(summary, /G2: 30 new findings/);
  assert.doesNotMatch(summary, /G1/);
});

test('no agent can approve, merge or baseline', () => {
  for (const id of agentIds) {
    for (const tool of allowedGatewayTools(id)) {
      assert.ok(!/approve|merge|baseline|publish/.test(tool),
        `${id} may call ${tool}, which would be self-approval`);
    }
  }
});
