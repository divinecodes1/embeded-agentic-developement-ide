/**
 * Smoke test for the packaged VS Code extension bundle.
 *
 * Loads the shipped dist/extension.js against a stubbed `vscode` host. This
 * catches the failure modes that only appear once the extension is bundled and
 * installed: an import-time crash, a missing export, a contributed command that
 * is never registered, and a VSIX that ships no bundle at all.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import Module from "node:module";
import { createRequire } from "node:module";
import { readFileSync, existsSync, readdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const extensionRoot = path.join(here, "..", "packages", "vscode-ext");
const bundlePath = path.join(extensionRoot, "dist", "extension.js");
const manifest = JSON.parse(readFileSync(path.join(extensionRoot, "package.json"), "utf8"));

/** Minimal stand-in for the parts of the VS Code API the extension touches. */
function makeVscodeStub(record) {
  const disposable = { dispose() {} };
  return {
    window: {
      registerTreeDataProvider: () => disposable,
      showErrorMessage: () => undefined,
      showInformationMessage: () => undefined,
      showWarningMessage: () => undefined,
      withProgress: async (_o, fn) => fn({ report() {} }, { onCancellationRequested: () => disposable }),
      showQuickPick: async () => undefined,
      createWebviewPanel: () => ({ webview: { html: "", onDidReceiveMessage: () => disposable },
                                   onDidDispose: () => disposable, reveal() {}, dispose() {} }),
      showTextDocument: async () => undefined,
    },
    commands: {
      registerCommand: (id) => { record.commands.push(id); return disposable; },
      executeCommand: async (id) => { record.executed.push(id); },
    },
    workspace: {
      workspaceFolders: [{ uri: { fsPath: path.join(here, "fixtures") } }],
      isTrusted: true,
      getConfiguration: () => ({ get: () => undefined }),
      createFileSystemWatcher: () => ({ onDidChange: () => disposable, onDidCreate: () => disposable, dispose() {} }),
      onDidChangeWorkspaceFolders: () => disposable,
      textDocuments: [],
      openTextDocument: async () => ({ getText: () => "", positionAt: () => ({}) }),
      applyEdit: async () => true,
    },
    chat: { createChatParticipant: (id) => { record.participants.push(id); return { iconPath: null }; } },
    ThemeIcon: class { constructor(id) { this.id = id; } },
    EventEmitter: class { constructor() { this.event = () => disposable; } fire() {} },
    TreeItem: class { constructor(label) { this.label = label; } },
    TreeItemCollapsibleState: { None: 0, Collapsed: 1, Expanded: 2 },
    ProgressLocation: { Notification: 15 },
    Uri: { file: (p) => ({ fsPath: p, toString: () => `file://${p}` }) },
    Range: class {}, Position: class {}, WorkspaceEdit: class {
      replace() {} insert() {} createFile() {}
    },
    LanguageModelChatMessage: { User: (t) => ({ role: "user", content: t }) },
    ViewColumn: { One: 1 },
  };
}

function loadBundle(stub) {
  const original = Module._load;
  const require = createRequire(bundlePath);
  Module._load = function (request, parent, isMain) {
    if (request === "vscode") return stub;
    return original.call(this, request, parent, isMain);
  };
  try {
    delete require.cache?.[bundlePath];
    return require(bundlePath);
  } finally {
    Module._load = original;
  }
}

test("the extension bundle exists and inlines the shared core", () => {
  assert.ok(existsSync(bundlePath), "dist/extension.js must exist — run pnpm run bundle");
  const source = readFileSync(bundlePath, "utf8");
  assert.ok(source.includes("proposalInstructions"),
    "@esd-ai/core must be inlined so the VSIX needs no pnpm symlink farm at runtime");
  assert.ok(!source.includes('require("@esd-ai/core")'),
    "the bundle must not require the workspace package at runtime");
});

test("the bundle activates and registers every contributed command", () => {
  const record = { commands: [], executed: [], participants: [] };
  const extension = loadBundle(makeVscodeStub(record));

  assert.equal(typeof extension.activate, "function", "activate must be exported");
  assert.equal(typeof extension.deactivate, "function", "deactivate must be exported");

  const context = { subscriptions: [], extensionPath: extensionRoot };
  extension.activate(context);

  for (const contributed of manifest.contributes.commands) {
    assert.ok(record.commands.includes(contributed.command),
      `contributed command ${contributed.command} was never registered`);
  }
  assert.ok(record.participants.includes("esd-ai.esd"), "the @esd chat participant must register");
  assert.ok(context.subscriptions.length > 0, "activation must register disposables");

  extension.deactivate();
});

test("the packaged VSIX ships the bundle and no source", () => {
  const vsix = readdirSync(extensionRoot).filter((f) => f.endsWith(".vsix"));
  assert.ok(vsix.length > 0, "no .vsix found — run pnpm run package");
  const bytes = readFileSync(path.join(extensionRoot, vsix[0]));
  const names = [];
  // Read the central directory file names straight out of the zip container.
  for (let i = 0; i < bytes.length - 4; i++) {
    if (bytes.readUInt32LE(i) === 0x02014b50) {
      const length = bytes.readUInt16LE(i + 28);
      names.push(bytes.subarray(i + 46, i + 46 + length).toString("utf8"));
    }
  }
  assert.ok(names.includes("extension/dist/extension.js"), `bundle missing from VSIX: ${names}`);
  assert.ok(names.some((n) => n === "extension/package.json"), "manifest missing from VSIX");
  assert.ok(!names.some((n) => n.startsWith("extension/src/")), "the VSIX must not ship TypeScript sources");
  assert.ok(!names.some((n) => n.endsWith(".map")), "the VSIX must not ship source maps");
});
