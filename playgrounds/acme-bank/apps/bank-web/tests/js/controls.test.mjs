import assert from 'node:assert/strict';
import { test } from 'node:test';

import { flush, installDom, text } from './dom-stub.mjs';

const page = installDom({ ids: ['open-tokens', 'tokens', 'tokens-close', 'tokens-copy', 'tokens-copied', 'tokens-value',
  'tokens-body', 'announcer', 'toasts', 'modes', 'composer', 'send', 'message', 'money-form', 'money-send', 'money-from'] });
const { state } = await import('../../static/js/store.js');
const { initTokens } = await import('../../static/js/tokens.js');
const { initComposer } = await import('../../static/js/composer.js');
const { hydrate } = await import('../../static/js/icons.js');

test('the token drawer copies its selected value and clears it when closed', async () => {
  state.persona = { id: 'fixture' };
  state.gateway = true;
  const requested = [];
  const raw = 'fixture-value';
  globalThis.fetch = async (url, options) => {
    requested.push([url, options.method]);
    return { ok: true, status: 200, json: async () => (url === '/api/token' ? { access_token: raw } : {
      user: { sub: 'demo' }, delegated: { sub: 'delegated', act: { sub: 'assistant' }, accounts: ['Example'] },
    }) };
  };
  const copied = [];
  globalThis.navigator.clipboard = { writeText: async (value) => { copied.push(value); } };
  initTokens();
  page.ids['open-tokens'].click();
  await flush();
  assert.deepEqual(requested, [['/api/tokens', 'GET'], ['/api/token', 'POST']]);
  assert.equal(page.ids.tokens.modal, true);
  const delegated = page.ids['tokens-body'].querySelectorAll('section')[1];
  assert.deepEqual(delegated.querySelectorAll('dd').map(text), ['delegated', 'assistant', 'Example']);
  page.ids['tokens-copy'].click();
  await flush();
  assert.deepEqual(copied, [raw]);
  assert.equal(text(page.ids['tokens-copied']), 'Copied');
  globalThis.navigator.clipboard.writeText = async () => { throw new Error('Clipboard unavailable'); };
  page.ids['tokens-copy'].click();
  await flush();
  assert.equal(page.focused(), page.ids['tokens-value']);
  assert.match(text(page.ids['tokens-copied']), /Selected/);
  page.ids['tokens-close'].click();
  assert.equal(page.ids['tokens-value'].value, '');
  assert.equal(page.ids.tokens.modal, false);
});

test('the payment mode preserves keyboard focus on change and Escape returns to asking', () => {
  const ask = page.doc.createElement('input');
  ask.value = 'ask';
  ask.checked = true;
  const pay = page.doc.createElement('input');
  pay.value = 'pay';
  page.ids.modes.append(ask, pay);
  state.mode = 'ask';
  initComposer();
  pay.focus();
  pay.checked = true;
  pay.dispatchEvent(new Event('change'));
  assert.equal(state.mode, 'pay');
  assert.equal(page.focused(), pay);
  assert.equal(page.ids.composer.hidden, true);
  assert.equal(page.ids['money-form'].hidden, false);
  assert.equal(ask.checked, false);
  page.ids['money-form'].dispatchEvent(new Event('keydown', { key: 'Escape' }));
  assert.equal(state.mode, 'ask');
  assert.equal(page.focused(), page.ids.message);
  assert.equal(ask.checked, true);
  pay.dispatchEvent(new Event('click', { detail: 1 }));
  assert.equal(state.mode, 'pay');
  assert.equal(page.focused(), page.ids['money-from']);
});


test('icon placeholders become decorative SVGs exactly once', () => {
  const root = page.doc.createElement('div');
  const holders = ['logo', 'send'].map((name) => {
    const holder = page.doc.createElement('span');
    holder.dataset.icon = name;
    root.append(holder);
    return holder;
  });
  hydrate(root);
  const shapes = holders.map((holder) => holder.querySelector('svg'));
  assert.deepEqual(shapes.map((shape) => shape.getAttribute('aria-hidden')), ['true', 'true']);
  assert.equal(shapes[0].querySelector('rect').classList.contains('logo-tile'), true);
  assert.ok(shapes[1].querySelector('path'));
  assert.equal(root.querySelectorAll('[data-icon]').length, 0);
  hydrate(root);
  assert.deepEqual(holders.map((holder) => holder.querySelector('svg')), shapes);
});
