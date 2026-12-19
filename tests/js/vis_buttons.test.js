'use strict';
// The Map page's visualizer pick list: vis_buttons.js copies the page's #vis-choices buttons into each menu and keeps them in step.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');

const APP = fs.readFileSync(path.join(__dirname, '..', '..', 'src', 'metarmap', 'web', 'static', 'vis_buttons.js'), 'utf8');
const IDS = ['flight_category', 'wind', 'pressure'];

// vis_buttons.tpl's markup (call=False), Flight Category lit
const choices = '<div id="vis-choices" hidden>' + IDS.map((id, n) =>
    '<button class="vis-opt' + (n ? '' : ' on') + '" type="button" aria-pressed="' + (n ? 'false' : 'true') + '" data-id="' + id +
    '" data-name="' + id + '" data-call="/visualizer/' + id + '" data-then="home"><span class="nm">' + id +
    '</span><span class="tag">skipped</span></button>').join('') + '</div>';

function load() {
    const dom = new JSDOM('<!DOCTYPE html><body>' + choices + '<div id="menu"></div></body>', { runScripts: 'outside-only', url: 'http://chart.test/map' });
    dom.window.eval(APP);
    const d = dom.window.document;
    return { w: dom.window, d, menu: d.getElementById('menu'), source: d.getElementById('vis-choices') };
}
const state = (root) => [...root.querySelectorAll('.vis-opt')].map((b) =>
    b.dataset.id + (b.classList.contains('on') ? ' on' : '') + (b.classList.contains('skipped') ? ' skipped' : '') + ' ' + b.getAttribute('aria-pressed'));

test('a pick list gets a copy of every button, without the Home page\'s data-call', () => {
    const { w, menu, source } = load();
    const picked = [];
    w.metarmapVisButtons.copy(source, menu, 'pressure', (id) => picked.push(id));
    assert.deepStrictEqual(state(menu), ['flight_category false', 'wind false', 'pressure on true']);
    assert.strictEqual(menu.querySelectorAll('.vis-opt[data-call], .vis-opt[data-then]').length, 0);
    assert.strictEqual(source.querySelectorAll('.vis-opt').length, 3);  // the source is left as it was
    menu.querySelector('[data-id=wind]').click();
    assert.deepStrictEqual(picked, ['wind']);
});

test('a sync moves on, aria-pressed and skipped on the copies and on the page\'s list, and clears them later', () => {
    const { w, d, menu, source } = load();
    w.metarmapVisButtons.copy(source, menu, 'flight_category', () => {});
    w.metarmapVisButtons.mark(d, 'wind', ['pressure']);
    const want = ['flight_category false', 'wind on true', 'pressure skipped false'];
    assert.deepStrictEqual(state(menu), want);
    assert.deepStrictEqual(state(source), want);
    w.metarmapVisButtons.mark(d, 'pressure', []);
    const later = ['flight_category false', 'wind false', 'pressure on true'];
    assert.deepStrictEqual(state(menu), later);
    assert.deepStrictEqual(state(source), later);
    w.metarmapVisButtons.mark(d, 'pressure', null);  // no skip list in the poll: skipped is left alone
    w.metarmapVisButtons.mark(d, 'wind', ['pressure']);
    w.metarmapVisButtons.mark(d, 'wind', null);
    assert.deepStrictEqual(state(menu), want);
});
