"""Explore confirmed call sites and follow code in an offline report."""

CONTROLS = r"""
const panel = el('calls-panel'), tree = el('calls-tree'), follow = el('calls-follow');
const items = () => all('#calls-tree [role=treeitem]');
const selected = () => one('#calls-tree [aria-selected=true]');
const named = name => items().filter(item => item.querySelector('b').textContent === name);
const root = () => items()[0].querySelector('b').textContent;
const sites = rows => rows.map(item => item.querySelector('.call-site').textContent);
function key(key,shiftKey=false) {
    tree.dispatchEvent(new KeyboardEvent('keydown',{key,shiftKey,bubbles:true,cancelable:true}));
}
function fits() {
    return panel.scrollWidth <= panel.clientWidth && tree.scrollWidth <= tree.clientWidth &&
        panel.getBoundingClientRect().bottom <= innerHeight && one('#assembly .code').clientHeight > 0;
}
"""

CHECKS = CONTROLS + r"""
check(panel.hidden && el('calls').getAttribute('aria-expanded') === 'false', 'call tree begins closed');
press('l',true);
check(!panel.hidden && tree === document.activeElement && follow.checked && fits(),
    'Alt+L opens the tree without covering the code');
check(root() === 'gcd' && items().length === 1 && el('calls-site').disabled,
    'an incoming reference in the listing never becomes a callee');
click('#calls-callers');
check(named('main').length === 1 && sites(named('main'))[0] === '0x1002267',
    'incoming edge shows caller and exact call instruction');
key('ArrowRight');
check(selected() === named('main')[0] && tree.getAttribute('aria-activedescendant') === selected().id,
    'right enters a branch');
key('ArrowLeft');
key('ArrowLeft');
check(items().length === 1 && selected().getAttribute('aria-expanded') === 'false', 'left returns and collapses');
click('#calls-tree .call-arrow');
named('main')[0].click();
follow.click();
click('[data-layout=source]');
check(el('calls').offsetWidth && el('calls').closest('#source'), 'keep the control in code-only view');
await navigate(() => key('Enter',true));
check(el('name').textContent === 'main' && root() === 'gcd' && !el('assembly').hidden &&
    one('#assembly .active')?.textContent.includes('CALL gcd') && location.hash.endsWith('/0x1002267'),
    'go to the incoming instruction from a pinned tree and reveal its assembly');
await navigate(() => click('#calls-target'));
check(el('name').textContent === 'gcd' && location.hash === '#0x1001f40',
    'target goes to the receiver even when the row names the caller');
await navigate(() => key('Enter'));
check(el('name').textContent === 'main' && root() === 'gcd', 'open the highlighted caller while pinned');
follow.click();
check(root() === 'main', 'resume following the current function immediately');
click('#calls-callees');
named('fibonacci')[0].querySelector('.call-arrow').click();
check(sites(named('fibonacci').slice(1)).join() === '0x10020bf,0x10020cd' &&
    named('fibonacci').slice(1).every(row => row.textContent.includes('recursive') && !row.hasAttribute('aria-expanded')),
    'keep both recursive call sites without expanding a cycle');
key('ArrowLeft');
check(named('fibonacci').length === 1, 'collapse one branch independently');
named('copy_twice')[0].click();
click('#calls-center');
check(!follow.checked && root() === 'copy_twice' && items().length === 8 &&
    sites(named('snprintf')).join() === '0x100214f,0x100216e', 'use a new root and retain repeated calls');
named('snprintf')[1].click();
check(el('calls-open').disabled && el('calls-target').disabled && !el('calls-site').disabled &&
    selected().textContent.includes('import'), 'allow only real navigation for external destinations');
click('#calls-full');
check(root() === 'int copy_twice(char *a)' && selected().textContent.includes('libc.so.6!snprintf') && fits(),
    'long labels use the recovered function signature and actual import library');
click('#calls-full');
await navigate(() => click('#calls-site'));
check(one('#assembly .active')?.textContent.includes('snprintf') && location.hash.endsWith('/0x100216e'),
    'go to the second of two calls through the import stub');
click('#calls-center');
check(root() === 'snprintf' && named('copy_twice').length === 2 &&
    el('calls-callers').getAttribute('aria-pressed') === 'true', 'inspect all callers of an import');
follow.click();
check(root() === 'copy_twice', 'return from the import to current code');
await navigate(() => click('#next'));
check(root() === el('name').textContent && root() === 'main', 'follow ordinary result navigation');
key('Escape');
check(panel.hidden && document.activeElement === el('calls'), 'escape returns focus to the control');
click('#commands');
all('#commands-list button').find(node => node.textContent.startsWith('Call tree')).click();
check(!panel.hidden && root() === 'main' && fits(), 'reopen from commands');
click('#calls-close');
"""

PAGES = CONTROLS + r"""
// A synthetic fan-out exercises page boundaries independently of sample size.
const owner = functions[0].at, target = functions[1].at;
report.calls = Array.from({length:205},(_,i) => ({function:owner,site:'0x'+(i+1).toString(16),target}));
click('#calls');
check(items().length === 100 && fits(), 'keep a large tree to one page of DOM nodes');
click('#calls-pages button:last-child');
check(selected().dataset.index === '100' && items().length === 100, 'next page picks its first item');
key('ArrowUp');
check(selected().dataset.index === '99', 'arrow up crosses a page boundary');
key('End');
check(items().length === 6 && selected().dataset.index === '205' && fits(), 'end selects the last site');
key('ArrowLeft');
check(selected().dataset.index === '0', 'return to an ancestor on another page');
key('ArrowLeft');
check(items().length === 1 && !one('#calls-pages button'), 'collapsing removes stale page controls');
"""

EXTRA_PROBES = {"calls-pages": ("functions", PAGES, "390,844")}
