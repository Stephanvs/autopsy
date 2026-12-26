"""Verify sorting, paging and keyboard navigation in offline result lists."""

CONTROLS = r"""
const names = () => all('.item span:first-child').map(n => n.textContent);
const sites = () => all('.item small:last-child').map(n => n.textContent);
function change(rule, which, value) {
    const select = el('sort-rules').children[rule].children[which];
    select.value = value;
    select.dispatchEvent(new Event('change'));
}
const key = key => el('query').dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true}));
"""

CHECKS = CONTROLS + r"""
const original = names();
click('#sort');
check(el('sort-dialog').open && one('#sort-rules select').value === 'name', 'sort by function');
change(0,0,'at');
change(0,1,'desc');
click('#sort-apply');
const addressesShown = sites().map(BigInt);
check(addressesShown.every((v,i,a) => !i || v < a[i-1]), 'descending addresses');
check(one('.item[aria-current] span').textContent === 'gcd', 'keep the active function');
click('#sort');
click('#sort-reset');
click('#sort-cancel');
check(sites().map(BigInt).join() === addressesShown.join(), 'cancel leaves order intact');
click('#sort');
change(0,0,'name');
change(0,1,'asc');
click('#sort-apply');
check(names().join() === original.slice().sort((a,b) => a.localeCompare(b,'en')).join(), 'ascending names');
el('query').focus();
search('co');
check(names().join() === 'copy_twice,countdown', 'filter in sorted order');
await navigate(() => key('ArrowUp'));
check(el('name').textContent === 'countdown' && document.activeElement === el('query'), 'up from no selection');
await navigate(() => key('ArrowUp'));
check(el('name').textContent === 'copy_twice', 'up through matches');
await navigate(() => key('ArrowDown'));
key('Enter');
check(document.activeElement !== el('query') && location.hash === one('.item:last-child').hash &&
      el('name').textContent === 'countdown', 'enter keeps the result reached with arrows');
search('');
click('#sort');
click('#sort-reset');
click('#sort-apply');
check(names().join() === original.join() && !el('sort').classList.contains('sorted'), 'restore original order');
"""

PAGED = CONTROLS + r"""
check(el('sort').disabled, 'single function');
click('#strings');
click('#sort');
check(el('sort-dialog').scrollWidth <= el('sort-dialog').clientWidth, 'sort dialog fits');
click('#sort-add');
check(one('#sort-rules > div:last-child option[value="text"]').disabled, 'no duplicate columns');
change(1,0,'site');
change(1,1,'desc');
click('#sort-add');
click('#sort-add');
check(el('sort-add').disabled, 'limit sort rules to the available columns');
click('#sort-rules > div:last-child button');
click('#sort-rules > div:last-child button');
click('#sort-apply');
search('item');
check(names()[0] === '"item 2"' && names()[8] === '"item 10"' && names().at(-1) === '"item 100"',
      'natural sort includes rows on later pages');
search('測試');
check(sites().join() === '0x1001f41,0x1001f40', 'descending secondary sort for ties');
click('#imports');
check(!el('sort').classList.contains('sorted') && sites()[0] === '0x1001f40', 'per-list order');
click('#sort');
change(0,0,'target');
click('#sort-add');
change(1,0,'site');
change(1,1,'desc');
click('#sort-apply');
check(sites()[0] === '0x1001fa4', 'sort imports by target then use');
el('query').focus();
await navigate(() => key('ArrowUp'));
check(sites().length === 1 && el('status').textContent === '0x1001f40', 'show last result on second page');
await navigate(() => key('ArrowUp'));
check(sites().length === 100 && el('status').textContent === '0x1001f41', 'move back across a page boundary');
click('#strings');
search('測試');
check(sites().join() === '0x1001f41,0x1001f40', 'recover saved order');
// Adjacent high addresses would compare equal if converted to JavaScript numbers.
const rows = views.strings.rows;
rows[0].storage = '0xffffffffffffffff';
rows[1].storage = '0xfffffffffffffffe';
rows[2].storage = '0xb';
rows[3].storage = '0x10';
search('');
click('#sort');
click('#sort-reset');
click('#sort-add');
change(0,0,'storage');
click('#sort-apply');
check(names().slice(0,2).join() === '"item 2","item 3"', 'compare variable-width hex by value');
search('測試');
check(sites().join() === '0x1001f41,0x1001f40', 'preserve every address bit');
"""

EXTRA_PROBES = {"sort-paged": ("paged", PAGED, "390,844")}
