import assert from 'node:assert/strict';
import { test } from 'node:test';
import { StdioTransport } from '../packages/vscode-ext/dist/transport.js';

const make = (timeoutMs = 1000) => new StdioTransport({ command: process.execPath, args: ['tests/fixtures/mcp-server.cjs'], cwd: process.cwd(), timeoutMs });

test('real stdio handshake sends an ID-less notification and handles concurrent callers', async () => {
  const client = make();
  try {
    const results = await Promise.all([client.call('echo', 1), client.call('echo', 2)]);
    assert.deepEqual(results, [{ value: 1, unicode: '測定' }, { value: 2, unicode: '測定' }]);
  } finally { client.dispose(); }
});
test('timeout rejects instead of leaving a spinner forever', async () => {
  const client = make(50);
  try { await assert.rejects(client.call('hang', {}), /timed out/); } finally { client.dispose(); }
});
test('process death rejects pending requests', async () => {
  const client = make();
  try { await assert.rejects(client.call('exit', {}), /exited/); } finally { client.dispose(); }
});
test('malformed stdout fails rather than being silently swallowed', async () => {
  const client = make();
  try { await assert.rejects(client.call('invalid', {}), /Invalid MCP output/); } finally { client.dispose(); }
});
test('cancellation ends an in-flight tool call', async () => {
  const client = make();
  try {
    await client.start();
    const abort = new AbortController();
    const pending = client.call('hang', {}, abort.signal);
    setTimeout(() => abort.abort(), 30);
    await assert.rejects(pending, /cancelled/);
  } finally { client.dispose(); }
});
