const readline = require('node:readline');
let initialized = false;
const lines = readline.createInterface({ input: process.stdin });
const reply = (id, result) => process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id, result }) + '\n');
lines.on('line', (line) => {
  const request = JSON.parse(line);
  if (request.method === 'initialize') return reply(request.id, { protocolVersion: '2024-11-05', capabilities: {}, serverInfo: { name: 'fixture', version: '1' } });
  if (request.method === 'notifications/initialized') {
    if ('id' in request) process.exit(2);
    initialized = true;
    return;
  }
  if (!initialized) process.exit(3);
  if (request.method === 'hang') return;
  if (request.method === 'exit') return process.exit(4);
  if (request.method === 'invalid') return process.stdout.write('not JSON\n');
  if (request.method === 'notifications/cancelled') return;
  reply(request.id, { value: request.params, unicode: '測定' });
});
