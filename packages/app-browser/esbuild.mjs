/**
 * This file can be edited to adjust the ESBuild build process.
 * To reset, delete this file and rerun theia build again.
 */
import { browserOptions, watch } from './gen-esbuild.browser.mjs';
import { nodeOptions } from './gen-esbuild.node.mjs';

import esbuild from 'esbuild';

// These modules are optional native integrations. Theia loads them at runtime
// when the host supports them; keeping them external allows the reproducible
// bundle to build on Windows hosts without Spectre libraries while preserving
// the normal Linux/container runtime dependencies.
const optionalNativeModules = {
    name: 'esd-optional-native-modules',
    setup(build) {
        for (const moduleName of ['@vscode/windows-ca-certs', '@parcel/watcher-win32-x64']) {
            build.onResolve({ filter: new RegExp(`^${moduleName.replace('/', '\\/')}$`) }, () => ({ external: true }));
        }
    }
};

nodeOptions.plugins = [optionalNativeModules, ...nodeOptions.plugins];

const browserContext = await esbuild.context(browserOptions);
const nodeContext = await esbuild.context(nodeOptions);


if (watch) {
    await Promise.all([
        browserContext.watch(),
        nodeContext.watch(),
    ]);
} else {
    try {
        await browserContext.rebuild();
        await browserContext.dispose();
        await nodeContext.rebuild();
        await nodeContext.dispose();
    } catch {
        process.exit(1);
    }
}
