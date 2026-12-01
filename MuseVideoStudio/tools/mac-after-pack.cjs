// electron-builder afterPack: macOS only. Apple Silicon refuses to run unsigned code, and we have no Apple Developer ID,
// so sign ad hoc ("-"): the bundled ffmpeg/ffprobe first, then the whole .app. Gatekeeper still asks on first open (documented in README).
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

function signApp(app, { run = (file, args) => execFileSync(file, args, { stdio: 'inherit' }), exists = fs.existsSync, chmod = fs.chmodSync } = {}) {
  const helpers = ['ffmpeg', 'ffprobe'].map(name => path.join(app, 'Contents', 'Resources', 'ffmpeg', name)).filter(file => exists(file));
  for (const file of helpers) { chmod(file, 0o755); run('codesign', ['--force', '--sign', '-', file]); }
  run('codesign', ['--force', '--deep', '--sign', '-', app]);
  run('codesign', ['--verify', '--deep', '--strict', app]);
  return helpers.length;
}

exports.signApp = signApp;
exports.default = async function afterPack(context) {
  if (context.electronPlatformName !== 'darwin') return;
  const app = path.join(context.appOutDir, `${context.packager.appInfo.productFilename}.app`);
  const helpers = signApp(app);
  console.log(`Ad-hoc signed ${path.basename(app)} (${helpers} bundled helper programs)`);
};
