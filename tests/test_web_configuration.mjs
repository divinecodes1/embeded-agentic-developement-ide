import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Resolve from the process working directory so Windows paths containing
// spaces are not double-prefixed by URL/path conversion in Node's test runner.
const root = path.resolve(process.cwd());

const fileExists = (rel) => fs.existsSync(path.join(root, rel));

const readJson = (rel) => JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));
const readYamlText = (rel) => fs.readFileSync(path.join(root, rel), 'utf8');

test('browser app build and test entry points are not placeholders', () => {
  const pkg = readJson('packages/app-browser/package.json');
  assert.notEqual(pkg.scripts.build, 'echo "Browser app build — placeholder"');
  assert.notEqual(pkg.scripts.test, 'echo "No tests yet"');
  assert.match(pkg.scripts.build, /theia build/i);
  assert.match(pkg.scripts.test, /node --test/i);
});

test('docker compose provides a non-root web service with health checks', () => {
  assert.ok(fileExists('docker-compose.yml'));
  const composeText = readYamlText('docker-compose.yml');
  assert.match(composeText, /esd-ai-web:/);
  assert.match(composeText, /user:\s*["']?1000:1000["']?/);
  assert.match(composeText, /3000:3000/);
  assert.match(composeText, /healthcheck:/);
  assert.match(composeText, /curl|wget|nc/);
});

test('web agent uses the OpenAI API configuration', () => {
  const service = fs.readFileSync(path.join(root, 'packages/theia-ext/src/node/esd-service.ts'), 'utf8');
  assert.match(service, /OPENAI_API_KEY/);
  assert.match(service, /api\.openai\.com\/v1/);
  assert.doesNotMatch(service, /ESD_OLLAMA|api\/chat/);
});

test('toolchain pins a published Ceedling release', () => {
  const dockerfile = fs.readFileSync(path.join(root, 'toolchain/Dockerfile'), 'utf8');
  const project = fs.readFileSync(path.join(root, 'examples/esp32-sensor-logger/project.yml'), 'utf8');
  assert.match(dockerfile, /gem install ceedling -v 1\.1\.9/);
  assert.match(project, /:ceedling_version:\s*1\.1\.9/);
  assert.doesNotMatch(dockerfile, /ceedling -v 0\.32\.0/);
});

test('web compose uses a persistent Theia runtime image', () => {
  const composeText = readYamlText('docker-compose.yml');
  const dockerfile = fs.readFileSync(path.join(root, 'packages/app-browser/Dockerfile.web'), 'utf8');
  assert.match(composeText, /dockerfile:\s*packages\/app-browser\/Dockerfile\.web/);
  assert.match(composeText, /working_dir:\s*\/workspace\/packages\/app-browser/);
  assert.match(dockerfile, /packages\/app-browser\/node_modules\/\.bin\/theia.*start/);
  assert.match(dockerfile, /npm install --global .*pnpm@12\.6\.0/);
  assert.match(dockerfile, /EXPOSE 3000/);
  assert.match(dockerfile, /HEALTHCHECK/);
});

test('web image copies the shared TypeScript configuration', () => {
  const dockerfile = fs.readFileSync(path.join(root, 'packages/app-browser/Dockerfile.web'), 'utf8');
  assert.match(dockerfile, /COPY package\.json pnpm-lock\.yaml pnpm-workspace\.yaml tsconfig\.base\.json/);
  assert.match(dockerfile, /rm -rf packages\/app-browser\/src-gen packages\/app-browser\/lib/);
});

test('web package declares Linux Theia runtime binaries', () => {
  const pkg = readJson('packages/app-browser/package.json');
  assert.equal(pkg.dependencies['@parcel/watcher-linux-x64-glibc'], '2.6.0');
  assert.equal(pkg.dependencies['@vscode/ripgrep-linux-x64'], '1.18.0');
});

test('evaluation task corpus includes at least 30 M2 tasks', () => {
  assert.ok(fileExists('eval/tasks'));
  const tasks = fs.readdirSync(path.join(root, 'eval/tasks')).filter((n) => n.endsWith('.json'));
  assert.ok(tasks.length >= 30, `Expected at least 30 task files, found ${tasks.length}`);
  const all = tasks.map((name) => readJson(path.join('eval', 'tasks', name)));
  assert.ok(all.every((task) => task.id && task.suite && task.prompt && task.expected));
});
