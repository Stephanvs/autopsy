"""Verify per-function read marks in an offline report."""

CHECKS = r"""
const toggle = el('read-toggle'), panesText = () => all('#panes .code').map(node => node.textContent).join();
const marked = () => all('#functions .item[data-read]').map(row => row.hash);
const tinted = node => getComputedStyle(node).backgroundImage !== 'none';
const currentRow = () => one('#functions .item[aria-current]');
const first = currentRow().hash, text = panesText();
check(toggle.type === 'checkbox' && toggle.getAttribute('aria-label') === 'Mark as read' &&
    !toggle.disabled && !toggle.checked && !marked().length, 'read control starts unchecked');
check(toggle.offsetWidth && one('.tools').scrollWidth <= one('.tools').clientWidth, 'toolbar fits');
const bracket = one('#source [data-bracket]');
bracket.click();
const url = location.href;
toggle.labels[0].click();
check(toggle.checked && marked().join() === first && currentRow().getAttribute('aria-description') === 'Read' &&
    tinted(currentRow()) && all('#panes .code').every(tinted), 'tint both panes and identify the marked function');
check(panesText() === text && bracket.classList.contains('picked') && location.href === url,
    'marking preserves text, selection and location');
search('main');
await Promise.resolve();
check(!marked().length && toggle.checked && all('#panes .code').every(tinted),
    'hiding the active row keeps the mark on the open function');
toggle.click();
check(!toggle.checked && !all('#panes .code').some(tinted) && el('query').value === 'main',
    'clear a filtered-out mark without changing the filter');
toggle.click();
const second = one('.item').hash;
await navigate(() => click('.item'));
check(!toggle.checked && !marked().length && !all('#panes .code').some(tinted), 'next function is independent');
click('[data-layout=assembly]');
toggle.click();
check(el('source').hidden && toggle.checked && tinted(one('#assembly .code')), 'mark in assembly view');
search('');
click('#sort');
click('#sort-apply');
await Promise.resolve();
check(marked().length === 2 && marked().includes(first) && marked().includes(second), 'restore marks after sorting');
click('#imports');
await Promise.resolve();
check(one('.item.use') && !marked().length && toggle.checked, 'an import use is not a function row');
click('#strings');
await Promise.resolve();
check(one('.item.use') && !marked().length && toggle.checked, 'a string use is not a function row');
click('#names');
click('[data-layout=source]');
await navigate(() => history.back());
check(toggle.checked && el('name').textContent === 'gcd' && tinted(one('#source .code')),
    'restore a read mark after going back in code view');
toggle.click();
check(!toggle.checked && marked().join() === second && !currentRow().hasAttribute('aria-description') &&
    !tinted(currentRow()) && !all('#panes .code').some(tinted), 'clear only the active mark');
functions.find(fn => fn.href === second).name = 'gcd';
search('gcd');
await Promise.resolve();
check(all('.item').length === 2 && marked().join() === second, 'identical names have distinct read marks');
// Put a full page of unread entries before both gcd rows in name order.
for (let n = 0; n < resultPage; n++) {
    const at = '0x' + (n+1).toString(16), name = 'a' + n;
    entries.push(entries[0]);
    functions.push({i:functions.length,name,label:name,at,href:'#'+at});
}
search('');
click('#sort');
click('#sort-apply');
click('#functions .paging button:first-child');
await Promise.resolve();
check(!marked().length && !toggle.checked, 'paging to other functions leaves the current state intact');
click('#functions .paging button:last-child');
await Promise.resolve();
check(marked().join() === second && !toggle.checked, 'restore only marked rows after paging back');
"""

EXTRA_PROBES = {
    "read-empty": ("empty", r"""
        check(el('read-toggle').disabled && !el('read-toggle').checked && !one('[data-read]'),
            'no function to mark in an empty export');
    """),
}
