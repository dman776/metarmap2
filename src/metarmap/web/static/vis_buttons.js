// MetarMap2: the square visualizer buttons (vis_buttons.tpl) in the Map page's and the Cockpit's Map tab's pick lists (map.js).
(function () {
    'use strict';

    // Each pick list gets copies of the page's #vis-choices buttons, and the Chart's state is shown by toggling classes on the existing ones.
    function markVisButtons(root, activeId, skip) {
        const buttons = root.querySelectorAll('button.vis-opt');
        for (let i = 0; i < buttons.length; i++) {
            const b = buttons[i];
            const on = b.dataset.id === activeId;
            b.classList.toggle('on', on);
            b.setAttribute('aria-pressed', on ? 'true' : 'false');
            if (skip) b.classList.toggle('skipped', skip.indexOf(b.dataset.id) >= 0);
        }
    }
    // copies the buttons of `source` into `menu`, the active one lit; pick(id) runs on a click
    function copyVisButtons(source, menu, activeId, pick) {
        const buttons = source ? source.querySelectorAll('button.vis-opt') : [];
        for (let i = 0; i < buttons.length; i++) {
            const b = buttons[i].cloneNode(true);
            b.removeAttribute('data-call');
            b.removeAttribute('data-then');
            b.addEventListener('click', function () { pick(b.dataset.id); });
            menu.appendChild(b);
        }
        markVisButtons(menu, activeId, null);
    }
    window.metarmapVisButtons = {mark: markVisButtons, copy: copyVisButtons};
})();
