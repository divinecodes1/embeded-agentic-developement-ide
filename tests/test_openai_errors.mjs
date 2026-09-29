import assert from 'node:assert/strict';
import { test } from 'node:test';
// Imported from the build output for the same reason as the other suites.
// Run `pnpm --filter @esd-ai/theia run build` before this suite.
import { openAiFailure } from '../packages/theia-ext/dist/node/esd-service.js';

test('a spent quota and a rate limit are not the same 429', () => {
  const quota = openAiFailure(429, 'gpt-6-astra',
    { code: 'insufficient_quota', message: 'You exceeded your current quota.' });
  // Retrying a spent quota just burns the user's time, so say so.
  assert.match(quota, /no quota left/i);
  assert.match(quota, /retrying will not help/i);

  const limited = openAiFailure(429, 'gpt-6-astra',
    { code: 'rate_limit_exceeded', message: 'Rate limit reached for gpt-6-astra' });
  assert.match(limited, /rate limit/i);
  assert.doesNotMatch(limited, /retrying will not help/i);
});

test('the reason OpenAI gave survives into the message', () => {
  const message = openAiFailure(429, 'gpt-6-astra', { message: 'Rate limit reached for requests' });
  assert.match(message, /Rate limit reached for requests/);
  // OpenAI already ends its messages with a period; no ".." in the result.
  assert.doesNotMatch(openAiFailure(401, 'm', { message: 'Incorrect API key provided.' }), /\.\./);
});

test('a rejected key and an unknown model name themselves', () => {
  assert.match(openAiFailure(401, 'gpt-6-astra', {}), /OPENAI_API_KEY/);
  assert.match(openAiFailure(403, 'gpt-6-astra', {}), /OPENAI_API_KEY/);
  assert.match(openAiFailure(404, 'gpt-6-astra', {}), /gpt-6-astra/);
  assert.match(openAiFailure(404, 'gpt-6-astra', {}), /OPENAI_MODEL/);
});

test('an unmapped status still reports the status', () => {
  assert.match(openAiFailure(500, 'm', undefined), /failed \(500\)/);
});
