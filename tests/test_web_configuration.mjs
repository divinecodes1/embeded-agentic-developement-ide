import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { readdirSync } from 'node:fs';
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
  // node, not curl/wget/nc: the slim runtime image has none of those, so a
  // shell probe exits 127 and the service can never become healthy.
  assert.match(composeText, /test:\s*\["CMD", "node"/);
  assert.doesNotMatch(composeText, /CMD-SHELL[^\]]*3000/);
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

// The portal has no toolchain of its own: every action in the ESD AI workbench
// is an authenticated call to the MCP gateway. These cover the wiring that
// makes `docker compose up` a working portal rather than an empty shell.

test('compose runs the MCP gateway from the toolchain image', () => {
  const composeText = readYamlText('docker-compose.yml');
  assert.match(composeText, /^\s{2}mcp:/m);
  assert.match(composeText, /dockerfile:\s*toolchain\/Dockerfile/);
  assert.match(composeText, /target:\s*gateway/);

  const dockerfile = fs.readFileSync(path.join(root, 'toolchain/Dockerfile'), 'utf8');
  assert.match(dockerfile, /FROM ceedling AS gateway/);
  assert.match(dockerfile, /CMD \["python3", "-m", "esd_mcp_pipeline\.http"\]/);
  assert.match(dockerfile, /healthz/i);
  assert.match(dockerfile, /EXPOSE 8090/);
});

test('the web backend is pointed at the gateway with a required token', () => {
  const composeText = readYamlText('docker-compose.yml');
  assert.match(composeText, /ESD_MCP_URL:\s*http:\/\/mcp:8090\/mcp/);
  // `:?` makes compose fail fast instead of starting a portal whose every
  // button would fail on a missing token.
  assert.match(composeText, /ESD_MCP_TOKEN:\s*\$\{ESD_MCP_TOKEN:\?/);
  assert.doesNotMatch(composeText, /ESD_MCP_TOKEN:\s*\$\{ESD_MCP_TOKEN:-/);
  // The gateway must accept the Host header the web backend will send.
  assert.match(composeText, /ESD_MCP_HOSTS:.*\bmcp:8090\b/);
});

test('both services see the project at one identical path', () => {
  const composeText = readYamlText('docker-compose.yml');
  const roots = [...composeText.matchAll(/ESD_WORKSPACE_ROOT:\s*(\S+)/g)].map((m) => m[1]);
  assert.equal(roots.length, 2, 'both the gateway and the web backend must set ESD_WORKSPACE_ROOT');
  assert.equal(roots[0], roots[1], 'the workbench sends the path it sees to the gateway');
  const mounts = [...composeText.matchAll(/-\s*\$\{ESD_PROJECT:-[^}]+\}:(\/\S+?)(?::\w+)?$/gm)].map((m) => m[1]);
  assert.equal(mounts.length, 2);
  assert.ok(mounts.every((m) => m === roots[0]), 'the project must be mounted at ESD_WORKSPACE_ROOT');
});

test('the gateway is not reachable from outside the compose network', () => {
  const composeText = readYamlText('docker-compose.yml');
  assert.doesNotMatch(composeText, /["']?8090:8090["']?/);
  assert.match(composeText, /depends_on:\s*\n\s*mcp:\s*\n\s*condition:\s*service_healthy/);
});

test('the Docker socket is confined to the opt-in proposals overlay', () => {
  assert.doesNotMatch(readYamlText('docker-compose.yml'), /docker\.sock/);
  assert.ok(fileExists('docker-compose.proposals.yml'));
  const overlay = readYamlText('docker-compose.proposals.yml');
  assert.match(overlay, /\/var\/run\/docker\.sock:\/var\/run\/docker\.sock/);
  assert.match(overlay, /ESD_HOST_WORKSPACE:\s*\$\{ESD_PROJECT_ABS:\?/);
});

test('the example env file documents the required token', () => {
  const env = readYamlText('.env.example');
  assert.match(env, /ESD_MCP_TOKEN=/);
  assert.match(env, /ESD_PROJECT=/);
  assert.match(env, /secrets\.token_urlsafe/);
});

test('every read-only service has a writable, correctly-owned HOME', () => {
  // Theia creates ~/.theia at startup. With read_only: true and no tmpfs for
  // HOME the backend died on "EROFS ... mkdir '/home/node/.theia'" and the
  // browser hung on the loading screen while still reporting healthy, because
  // the HTTP listener was already up when the exception fired.
  const composeText = readYamlText('docker-compose.yml');
  const homeMounts = composeText.match(/- \/home\/[a-z]+:[^\n]+/g) ?? [];
  assert.equal(homeMounts.length, 2, 'both services must mount a writable HOME');
  for (const mount of homeMounts) {
    assert.match(mount, /\brw\b/, `${mount} must be writable`);
    // Docker special-cases only /tmp to mode 1777; any other tmpfs mounts
    // root-owned 0755, so uid 1000 gets EACCES unless ownership is stated.
    assert.match(mount, /uid=1000/, `${mount} must be owned by the container user`);
    assert.match(mount, /gid=1000/, `${mount} must be owned by the container group`);
  }
});

test('every Theia package the generated entry points load is a declared dependency', () => {
  // pnpm's strict node_modules exposes only *declared* dependencies, but Theia's
  // generator emits frontend modules for transitive @theia packages too. esbuild
  // cannot resolve those, so it leaves a __require shim that throws
  // "Dynamic require of X is not supported" the moment the workbench boots —
  // a blank loading screen with the failure visible only in the browser console.
  const pkg = readJson('packages/app-browser/package.json');
  const declared = new Set(Object.keys(pkg.dependencies ?? {}));
  const generated = [
    'packages/app-browser/src-gen/frontend/index.js',
    'packages/app-browser/src-gen/backend/main.js',
    'packages/app-browser/src-gen/backend/server.js',
  ].filter(fileExists);
  assert.ok(generated.length > 0, 'generated entry points must be committed');

  const referenced = new Set();
  for (const rel of generated) {
    const text = fs.readFileSync(path.join(root, rel), 'utf8');
    for (const m of text.matchAll(/require\(['"](@theia\/[^/'"]+)/g)) {
      referenced.add(m[1]);
    }
  }
  const undeclared = [...referenced].filter((name) => !declared.has(name)).sort();
  assert.deepEqual(undeclared, [],
    `undeclared @theia dependencies would throw at runtime: ${undeclared.join(', ')}`);
});

test('the ESD AI view is reachable from the activity bar on every load', () => {
  const widget = fs.readFileSync(path.join(root, 'packages/theia-ext/src/browser/esd-widget.ts'), 'utf8');
  // A main-area view gets no activity bar icon, so there is no way back to it.
  assert.match(widget, /defaultWidgetOptions:\s*\{\s*area:\s*'left'/);
  assert.doesNotMatch(widget, /defaultWidgetOptions:\s*\{\s*area:\s*'main'/);
  assert.match(widget, /iconClass\s*=\s*'codicon/);
  // initializeLayout runs only for a fresh layout; a restored one needs this.
  assert.match(widget, /onDidInitializeLayout/);
  assert.match(widget, /tryGetWidget\(\)/);
});

test('the Theia extension is registered so the app generator wires it in', () => {
  const pkg = readJson('packages/theia-ext/package.json');
  const [entry] = pkg.theiaExtensions ?? [];
  assert.ok(entry, 'theiaExtensions must be declared or Theia never loads the view');
  assert.equal(entry.frontend, 'dist/browser/esd-frontend-module');
  assert.equal(entry.backend, 'dist/node/esd-backend-module');
  assert.equal(pkg.dependencies['@esd-ai/core'], 'workspace:*');
});

test('the browser app ships the Theia AI chat and agent views', () => {
  const pkg = readJson('packages/app-browser/package.json');
  // ai-core alone only contributes the "AI Features" settings stub; the chat
  // widget and the agents come from these.
  for (const name of ['@theia/ai-chat', '@theia/ai-chat-ui', '@theia/ai-ide', '@theia/ai-openai']) {
    assert.equal(pkg.dependencies[name], '1.76.0', `${name} must be a dependency`);
  }
});

test('AI is enabled and takes its key from the server environment', () => {
  const prefs = readJson('packages/app-browser/package.json').theia.frontend.config.preferences ?? {};
  // Theia hides every AI view behind this flag; default is off.
  assert.equal(prefs['ai-features.AiEnable.enableAI'], true);
  // Lets OPENAI_API_KEY come from the container env instead of the repository.
  assert.equal(prefs['ai-features.openAiOfficial.allowEnvironmentApiKey'], true);
  const composeText = readYamlText('docker-compose.yml');
  assert.match(composeText, /OPENAI_API_KEY:\s*\$\{OPENAI_API_KEY:-\}/);
  assert.doesNotMatch(composeText, /sk-[A-Za-z0-9_-]{20}/);
});

test('anything injecting MCPServerManager is bound in a ConnectionContainerModule', () => {
  // @theia/ai-mcp binds MCPServerManager inside a ConnectionContainerModule, so
  // one manager exists per frontend connection. A global BackendApplicationContribution
  // that injects it resolves to nothing and throws
  // "No matching bindings found for serviceIdentifier: Symbol(MCPServerManager)"
  // during backend startup, which takes the whole portal down.
  const nodeDir = 'packages/theia-ext/src/node';
  const files = readdirSync(path.join(root, nodeDir)).filter(f => f.endsWith('.ts'));
  const injectors = files.filter(f =>
    fs.readFileSync(path.join(root, nodeDir, f), 'utf8').includes('inject(MCPServerManager)'));
  if (injectors.length === 0) return;
  const moduleText = fs.readFileSync(path.join(root, nodeDir, 'esd-backend-module.ts'), 'utf8');
  assert.match(moduleText, /ConnectionContainerModule\.create/,
    `${injectors.join(', ')} inject MCPServerManager, so the backend module must bind them per connection`);
  assert.doesNotMatch(moduleText, /BackendApplicationContribution\)\.toService\(EsdAiSetupImpl\)/,
    'EsdAiSetupImpl must not be a global BackendApplicationContribution');
});
