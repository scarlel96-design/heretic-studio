import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

test('the shell reports a sidecar startup failure and still renders Studio', async () => {
  const vite = await createServer({
    root: fileURLToPath(new URL('../', import.meta.url)),
    server: { middlewareMode: true, ws: false, watch: null },
    appType: 'custom',
  });
  try {
    const { App } = await vite.ssrLoadModule('/src/App.tsx');
    function render(session) {
      globalThis.window = { location: { hash: '' }, __HERETIC_SESSION__: session };
      return renderToStaticMarkup(createElement(App));
    }

    const failed = render({ baseUrl: '', token: '', error: 'Bundled backend sidecar was not found.' });
    assert.match(failed, /data-backend="error"/);
    assert.match(failed, /role="alert"[^>]*>Local backend did not start\./);
    assert.match(failed, /<iframe[^>]*title="Heretic Studio"/);
    assert.doesNotMatch(failed, /Bundled backend sidecar was not found/);

    const preview = render(undefined);
    assert.match(preview, /data-backend="preview"/);
    assert.doesNotMatch(preview, /role="alert"/);

    const ready = render({ baseUrl: 'http://127.0.0.1:10000', token: 'fixture-token', error: '' });
    assert.match(ready, /data-backend="ready"/);
    assert.doesNotMatch(ready, /role="alert"/);
    assert.doesNotMatch(ready, /fixture-token/);
  } finally {
    delete globalThis.window;
    await vite.close();
  }
});
