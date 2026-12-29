import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const setupHtml = readFileSync(path.join(frontendDir, 'src/features/setup/setup_ui.html'), 'utf-8');
const setupCss = readFileSync(path.join(frontendDir, 'src/features/setup/setup.css'), 'utf-8');
const setupTs = readFileSync(path.join(frontendDir, 'src/features/setup/setup.ts'), 'utf-8');

test('setup UI has zero external CDN dependencies and defines all 7 workflow steps', () => {
  assert.doesNotMatch(setupHtml, /https?:\/\/[^\s"']*cdn/i, 'No external CDN URLs in setup_ui.html');
  assert.doesNotMatch(setupCss, /@import\s+url\(/i, 'No external CSS @import in setup.css');
  assert.doesNotMatch(setupTs, /@ts-nocheck/, 'setup.ts must remain strict TypeScript without @ts-nocheck');
  assert.match(setupHtml, /id="setup-root"/);
  assert.match(setupHtml, /id="pane"/);
  for (let i = 0; i <= 6; i += 1) {
    assert.match(setupTs, new RegExp(`step${i}\\s*:`), `Step ${i} label must exist in setup.ts`);
  }
});

test('setup UI supports 8 languages, 3 theme modes, reduced-motion, and Open UI accessible semantics', () => {
  for (const lang of ['en', 'ko-KR', 'ja', 'zh-CN', 'de', 'es', 'fr', 'pt-BR']) {
    assert.match(setupTs, new RegExp(`["']?${lang}["']?\\s*:`), `Missing locale bundle for ${lang} in setup.ts`);
  }
  assert.match(setupTs, /themeLight/);
  assert.match(setupTs, /themeDark/);
  assert.match(setupTs, /themeSystem/);
  assert.match(setupCss, /@media\s*\(prefers-reduced-motion:\s*reduce\)/);
  assert.match(setupHtml, /role="dialog"/);
  assert.match(setupHtml, /aria-modal="true"/);
  assert.match(setupTs, /role="progressbar"/);
  assert.match(setupHtml, /aria-live="assertive"/);
});

test('setup UI uses real native/backend IPC commands and never fabricates fake progress', () => {
  assert.match(setupTs, /"validate_install_path"/);
  assert.match(setupTs, /"start_install"/);
  assert.match(setupTs, /"cancel_install"/);
  assert.match(setupTs, /"launch_installed_app"/);
  assert.match(setupTs, /"open_install_folder"/);
  assert.doesNotMatch(setupTs, /runSim\s*\(/, 'Must not contain simulated demo runner in setup.ts');
});
