// Each invocation starts an independent WASM runtime and its normal GSE worker.
// Only the selected candidate archives cross the MEMFS boundary.
const fs = require('node:fs');
const path = require('node:path');
const [runtime, prefix, mode, ...selected] = process.argv.slice(2);
if (!['write', 'read'].includes(mode)) throw new Error('Expected queue archive write or read');
const files = selected.length ? selected : ['TRCQT.SAV', 'TRCQZ.SAV', 'PAIR.SAV'];
if (!files.every(name => /^(?:[A-Za-z0-9]+|auto\/Alpha Centauri Autosave [12])\.SAV$/.test(name))) throw new Error('Expected a save basename');
const directory = path.join(prefix, 'saves');
require('../gse-worker.cjs');
const wasm = require(path.resolve(runtime));
const initialize = wasm.onRuntimeInitialized;
wasm.onRuntimeInitialized = () => {
  initialize();
  if (mode === 'read') {
    wasm.FS.mkdirTree(directory);
    for (const name of files) {
      const file = path.join(directory, name);
      wasm.FS.mkdirTree(path.dirname(file));
      wasm.FS.writeFile(file, fs.readFileSync(file));
    }
  }
};
if (mode === 'write') {
  process.on('exit', (code) => {
    if (code !== 0) return;
    fs.mkdirSync(directory, { recursive: true });
    for (const name of files) {
      const file = path.join(directory, name);
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, wasm.FS.readFile(file), { flag: 'wx' });
    }
  });
}
