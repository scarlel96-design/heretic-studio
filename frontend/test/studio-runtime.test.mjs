import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const repoRoot = path.resolve(frontendDir, '..');
const studioSrc = readFileSync(path.join(frontendDir, 'src/features/studio/studio.ts'), 'utf-8');
const studioHtml = readFileSync(path.join(frontendDir, 'src/features/studio/heretic_studio.html'), 'utf-8');

function flatten(obj, prefix = '') {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      Object.assign(out, flatten(v, key));
    } else {
      out[key] = String(v);
    }
  }
  return out;
}

test('embedded LOCALES in studio.ts match locales/*.json verbatim for ko-KR, en, ja', () => {
  const m = studioSrc.match(/const LOCALES = (\{[\s\S]*?\n\});/);
  assert.ok(m, 'const LOCALES block must exist in studio.ts');
  const embedded = JSON.parse(m[1]);
  for (const lang of ['ko-KR', 'en', 'ja']) {
    const disk = flatten(JSON.parse(readFileSync(path.join(repoRoot, 'locales', `${lang}.json`), 'utf-8')));
    assert.deepEqual(embedded[lang], disk, `Embedded LOCALES['${lang}'] must match locales/${lang}.json`);
  }
});

test('all 8 locale files contain R02 runtime status and execution keys', () => {
  const required = [
    'app.mode_error',
    'app.mode_disconnected',
    'sidebar.status_error',
    'sidebar.status_disconnected',
    'header.run_job',
    'header.run_live',
    'header.cancel_job',
    'quick.banner_connected',
    'quick.banner_error',
    'quick.banner_disconnected',
    'quick.status_starting',
    'quick.status_job_running',
    'quick.status_job_completed',
    'quick.status_job_failed',
    'quick.status_job_cancelled',
    'quick.status_disconnected',
    'quick.progress_live_running',
    'quick.progress_live_done',
    'quick.progress_live_cancelled',
    'quick.progress_live_failed',
    'quick.progress_disconnected',
    'quick.progress_blocked',
    'quick.mode_dry_run',
    'quick.mode_live',
    'quick.mode_demo',
    'models.connected_ready',
  ];
  for (const lang of ['en', 'ko-KR', 'ja', 'zh-CN', 'de', 'es', 'fr', 'pt-BR']) {
    const flat = flatten(JSON.parse(readFileSync(path.join(repoRoot, 'locales', `${lang}.json`), 'utf-8')));
    for (const key of required) {
      assert.ok(flat[key] && flat[key].trim().length > 0, `${lang}.json missing ${key}`);
    }
  }
});

test('studio SSE log streaming never passes Bearer token in URL query string and uses real API endpoints', () => {
  assert.match(studioSrc, /\/api\/jobs\/start/);
  assert.match(studioSrc, /\/api\/jobs\/\$\{encodeURIComponent\(jobId\)\}\/cancel/);
  assert.match(studioSrc, /\/api\/jobs\/\$\{encodeURIComponent\(jobId\)\}\/logs/);
  assert.doesNotMatch(studioSrc, /new EventSource\(/, 'EventSource cannot send Authorization header; use fetch stream');
  assert.doesNotMatch(studioSrc, /token=\$\{/, 'Bearer token must never be placed in a query string');
  assert.doesNotMatch(studioSrc, /\?token=/, 'Bearer token must never be placed in a query string');
});

test('applyI18n delegates runtime status restoration to renderRuntimeStatus and HTML provides real/cancel controls', () => {
  const applyMatch = studioSrc.match(/function applyI18n\(\) \{[\s\S]*?\n    \}/);
  assert.ok(applyMatch, 'applyI18n must exist');
  assert.match(applyMatch[0], /renderRuntimeStatus\(\);/, 'applyI18n must call renderRuntimeStatus() at end');
  assert.match(studioHtml, /id="run-mode-select"/);
  assert.match(studioHtml, /id="cancel-job-btn"/);
  assert.match(studioHtml, /id="run-sim-label"/);
});
