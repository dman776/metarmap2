'use strict';
// The forecast time picker: legend.tpl's step buttons and app.js's click and poll handling, in jsdom.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const { settle } = require('./helper');

const WEB = path.join(__dirname, '..', '..', 'src', 'metarmap', 'web');
const APP = fs.readFileSync(path.join(WEB, 'static', 'app.js'), 'utf8');

// the steps list as legend.tpl renders it (Now lit), without the bottle syntax
const LIST = '<ol class="steps" aria-label="Forecast time">' +
    ['Now', '+3h', '+6h', '+12h'].map((l, n) => '<li data-step="' + n + '"' + (n ? '' : ' class="on"') +
        '><button type="button" aria-pressed="' + (n ? 'false' : 'true') + '">' + l + '</button></li>').join('') +
    '<li class="steps-note" role="presentation" hidden></li></ol>';

function load(handler) {
    const calls = [];
    const dom = new JSDOM('<!DOCTYPE html><body>' + LIST + '</body>', { runScripts: 'outside-only', url: 'http://chart.test/map' });
    const w = dom.window;
    w.fetch = (url, opts) => {
        calls.push({ url, method: opts.method, body: JSON.parse(opts.body), headers: opts.headers });
        const r = handler(calls.length);
        return Promise.resolve({ ok: r.status === 200, status: r.status, statusText: 'x', json: () => Promise.resolve(r.data || {}) });
    };
    w.eval(APP);
    const $ = (sel) => w.document.querySelector(sel);
    return { w, calls, $, close: () => w.close() };
}

const STEP = { labels: ['Now', '+3h', '+6h', '+12h'], index: 1, prefix: 'FC', pinned: false, pinnedIndex: null, pinSecondsLeft: null };

test('a click posts the step index as JSON and shows the Chart\'s answer', async () => {
    const answer = { ok: true, step: { ...STEP, index: 2, pinned: true, pinnedIndex: 2, pinSecondsLeft: 1800 } };
    const p = load(() => ({ status: 200, data: answer }));
    p.$('li[data-step="2"] button').click();
    await settle();
    assert.deepStrictEqual(p.calls.map((c) => [c.method, c.url, c.body]), [['POST', '/api/forecast-step', { index: 2 }]]);
    assert.strictEqual(p.calls[0].headers['Content-Type'], 'application/json');
    assert.ok(p.$('li[data-step="2"]').classList.contains('held'));
    assert.strictEqual(p.$('li[data-step="2"] button').getAttribute('aria-pressed'), 'true');
    assert.strictEqual(p.$('.steps-note').textContent, 'Holding +6h, back to auto in 30:00');  // from the answer
    assert.strictEqual(p.$('.steps-note').getAttribute('role'), 'presentation');
    p.close();
});

test('Now releases the pin: the note goes and Now is the auto highlight', async () => {
    const p = load(() => ({ status: 200, data: { ok: true, step: { ...STEP, index: 0 } } }));
    p.w.metarmapSteps.mark(p.w.document, { ...STEP, pinned: true, pinnedIndex: 3, pinSecondsLeft: 754 });
    assert.strictEqual(p.$('.steps-note').textContent, 'Holding +12h, back to auto in 12:34');
    assert.ok(p.$('li[data-step="3"]').classList.contains('held'));
    p.$('li[data-step="0"] button').click();
    await settle();
    assert.strictEqual(p.calls[0].body.index, 0);
    assert.strictEqual(p.$('.steps-note').hidden, true);
    assert.ok(!p.$('.held'));
    assert.ok(p.$('li[data-step="0"]').classList.contains('on'));
    p.close();
});

test('a poll marks the auto step, then a pin, then no steps', () => {
    const p = load(() => ({ status: 200 }));
    p.w.metarmapSteps.mark(p.w.document, STEP);
    assert.ok(p.$('li[data-step="1"]').classList.contains('on') && !p.$('li[data-step="0"]').classList.contains('on'));
    assert.strictEqual(p.$('.steps-note').hidden, true);
    p.w.metarmapSteps.mark(p.w.document, { ...STEP, index: 2, pinned: true, pinnedIndex: 2, pinSecondsLeft: 65 });
    assert.ok(p.$('li[data-step="2"]').classList.contains('held') && !p.$('.on'));
    assert.match(p.$('.steps-note').textContent, /back to auto in 1:05/);
    p.w.metarmapSteps.mark(p.w.document, null);
    assert.ok(!p.$('.on') && !p.$('.held'));
    assert.ok(p.$('.steps button').disabled);
    p.close();
});

test('an error from the Chart shows in a toast and leaves the highlight alone', async () => {
    const p = load(() => ({ status: 409, data: { error: 'This visualizer has no steps' } }));
    p.w.metarmapSteps.mark(p.w.document, STEP);
    p.$('li[data-step="3"] button').click();
    await settle();
    assert.match(p.$('#steps-toast').textContent, /This visualizer has no steps/);
    assert.strictEqual(p.$('#steps-toast').hidden, false);
    assert.ok(p.$('li[data-step="1"]').classList.contains('on'));
    assert.ok(!p.$('li[data-step="3"] button').disabled);
    p.close();
});

test('a click still works when something above stops it bubbling (Leaflet\'s legend box)', async () => {
    const p = load(() => ({ status: 200 }));
    p.$('.steps').addEventListener('click', (e) => e.stopPropagation());
    p.$('li[data-step="1"] button').click();
    await settle();
    assert.strictEqual(p.calls.length, 1);
    p.close();
});

test('aria-pressed is on the held step only (or Now when none is held); the cycling step is aria-current', () => {
    const p = load(() => ({ status: 200 }));
    const pressed = () => [...p.w.document.querySelectorAll('.steps button')].map((b) => b.getAttribute('aria-pressed'));
    const current = () => [...p.w.document.querySelectorAll('.steps button')].map((b) => b.getAttribute('aria-current'));
    p.w.metarmapSteps.mark(p.w.document, STEP);  // cycling on +3h
    assert.deepStrictEqual(pressed(), ['true', 'false', 'false', 'false']);
    assert.deepStrictEqual(current(), [null, 'step', null, null]);
    p.w.metarmapSteps.mark(p.w.document, { ...STEP, pinned: true, pinnedIndex: 3, pinSecondsLeft: 9 });
    assert.deepStrictEqual(pressed(), ['false', 'false', 'false', 'true']);
    assert.deepStrictEqual(current(), [null, null, null, null]);
    p.close();
});
