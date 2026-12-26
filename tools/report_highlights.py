"""Verify pinned identities, colors and lifetime in a standalone report."""

CHECKS = r"""
const dialog = el('highlights-dialog'), field = el('highlight-query');
const names = el('highlight-name'), color = el('highlight-color'), apply = el('highlight-apply');
const list = el('highlight-list'), clear = el('highlight-clear');
const locals = name => all('#source .local').filter(node => node.textContent === name);
const symbols = name => all('#panes .Name:not(.local)').filter(node => node.textContent === name);
const painted = (items,value) => items.length && items.every(node => node.dataset.highlight === value);
function filterNames(value) {
    field.value = value;
    field.dispatchEvent(new Event('input'));
}
function setColor(name) {
    color.value = name;
    color.dispatchEvent(new Event('change'));
}
function fits() {
    const body = one('#highlights-dialog .content');
    return dialog.scrollWidth <= dialog.clientWidth && body.scrollWidth <= body.clientWidth &&
        one('.tools').scrollWidth <= one('.tools').clientWidth;
}
const original = one('#source .code').textContent;
check(!dialog.open && !one('#panes [data-highlight]') && locals('a').length > 1, 'names start unpinned');
locals('a')[0].click();
press('h',true);
check(dialog.open && document.activeElement === names && names.value === locals('a')[0].dataset.highlightKey &&
    clear.disabled && fits(), 'Alt+H starts on the selected local');
check(color.value === 'Amber' && !apply.disabled, 'suggest the first free color');
apply.click();
check(painted(locals('a'),'Amber') && painted(locals('b'),undefined) && list.childElementCount === 1,
    'pin every use of one local, independently of other names');
const local = JSON.parse(locals('a')[0].dataset.local);
const localToken = value => token({text:'a',span:{ink:'Name',about:{LocalName:{local:value}}}},false);
check(localToken(local).dataset.highlight === 'Amber' &&
    !localToken({...local,set_at:'0x1001f55'}).dataset.highlight &&
    !localToken({...local,storage:{...local.storage,size:8}}).dataset.highlight,
    'distinguish values that reuse a register or storage location within the same function');
filterNames('b Local in gcd');
check(names.options.length === 1 && color.value === 'Mint', 'filter local names and suggest a distinct color');
apply.click();
check(painted(locals('b'),'Mint') && getComputedStyle(locals('a')[0]).backgroundColor !==
    getComputedStyle(locals('b')[0]).backgroundColor, 'show both pinned colors');
setColor('Violet');
apply.click();
check(list.childElementCount === 2 && painted(locals('b'),'Violet'), 'recolor without duplicating a pin');
filterNames('no such symbol');
check(names.disabled && apply.disabled && color.disabled && !clear.disabled, 'empty filters keep pin management available');
filterNames('SYMBOL AT 0X1001F40');
setColor('Blue');
apply.click();
check(symbols('gcd').length === 2 && painted(symbols('gcd'),'Blue') && fits(), 'pin matching symbol definitions in both panes');
check(!symbols('RBP').some(node => node.hasAttribute('data-highlight-key')), 'skip unrelated register names');
click('#highlights-close');
press('Escape');
check(!one('#panes .marked') && painted(locals('a'),'Amber') && one('#source .code').textContent === original,
    'temporary selection clears without removing pins or changing the code');
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'main').listing.at; });
check(painted(locals('a'),undefined) && painted(locals('b'),undefined), 'same spellings in another function stay unpinned');
check(symbols('gcd').length === 2 && painted(symbols('gcd'),'Blue'), 'follow the symbol across both call sites');
const call = symbols('gcd')[0];
call.focus();
press('h',true);
check(names.value === call.dataset.highlightKey && color.value === 'Blue' && apply.textContent === 'Update',
    'inspect a focused link without following it');
const remove = one('#highlight-list [data-highlight=Amber]').closest('.highlight-row').querySelector('button');
remove.click();
check(list.childElementCount === 2 && painted(symbols('gcd'),'Blue'), 'remove one local from another function');
click('#highlights-close');
await navigate(() => call.click());
render(panes[0],0);
check(painted(locals('a'),undefined) && painted(locals('b'),'Violet') && painted(symbols('gcd'),'Blue'),
    'reapply pins after navigating and rebuilding the source page');
press('p',true);
el('commands-query').value = 'Pinned highlights';
el('commands-query').dispatchEvent(new Event('input'));
click('#commands-list button');
check(dialog.open && list.childElementCount === 2, 'manage pins through Commands');
clear.click();
check(!one('#panes [data-highlight]') && clear.disabled && !list.childElementCount, 'clear all pins in both panes');
click('#highlights-close');

const parts = [], spans = [];
let offset = 0;
for (let i=0; i<402; i++) {
    const word = i === 401 ? '測試<img>' : 'symbol_' + i;
    const to = offset + encoder.encode(word).length;
    spans.push({from:offset,to,ink:'Name',at:null,about:{Name:{at:'0x' + (i+1).toString(16)}}});
    parts.push(word);
    offset = to+1;
}
panes[0] = pane('source',{text:parts.join('\n'),spans},'');
click('#highlights');
check(names.options.length === 100 && one('#highlights-dialog .paging button'), 'page a large name list');
filterNames('測試');
check(names.options.length === 1 && !dialog.querySelector('img') && !apply.disabled, 'search across pages and preserve literal text');
apply.click();
click('#highlights-close');
render(panes[0],401);
const target = one('#source [data-line="402"] .Name');
check(target.textContent === '測試<img>' && target.dataset.highlight === 'Amber' && !one('#source img'),
    'apply a pin to an offscreen use only when its code page is rendered');
"""
