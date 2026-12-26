"""Verify the optional syntax tree without touching the system clipboard."""

FIXTURE = "syntax"

CHECKS = r"""
const written = [];
let denied = false;
Object.defineProperty(navigator,'clipboard',{value:{writeText: async text => {
    if (denied) throw Error('Clipboard unavailable');
    written.push(text);
}}});
const dialog = el('syntax-dialog'), tree = el('syntax-tree'), field = el('syntax-query');
const items = () => all('#syntax-tree [role=treeitem]');
const selected = () => one('#syntax-tree [aria-selected=true]');
const active = () => entries[current].nodes[Number(selected().dataset.node)];
const fits = () => dialog.scrollWidth <= dialog.clientWidth && tree.scrollWidth <= tree.clientWidth &&
    el('syntax-assembly').getBoundingClientRect().bottom <= innerHeight;
function key(key,shiftKey=false) {
    tree.dispatchEvent(new KeyboardEvent('keydown',{key,shiftKey,bubbles:true,cancelable:true}));
}
function filterNodes(value) {
    field.value = value;
    field.dispatchEvent(new Event('input',{bubbles:true}));
}
check(report.syntax && el('syntax') && !dialog.open && !written.length, 'opt-in tree starts closed');
press('t',true);
check(dialog.open && document.activeElement === tree && fits(), 'open a keyboard-accessible tree with Alt+T');
check(items().length === entries[0].nodes.length && active().kind === 'Function' &&
    selected().textContent.includes('Function gcd [unsigned] @ 0x1001f40') &&
    tree.getAttribute('aria-activedescendant') === selected().id, 'show the typed root and every node');
key('ArrowRight');
check(active().kind === 'Parameter' && selected().textContent.includes('Parameter a #') &&
    selected().getAttribute('aria-level') === '2', 'select the first child and show its variable identity');
check(el('syntax-source').disabled && el('syntax-assembly').disabled, 'no invented origin for parameters');
key('ArrowLeft');
check(active().kind === 'Function', 'move back to parent');
click('#syntax-collapse');
check(items().length === 1 && selected().getAttribute('aria-expanded') === 'false', 'collapse the tree');
key('ArrowRight');
check(items().length > 1 && items().length < entries[0].nodes.length, 'open just one level after collapsing');
click('#syntax-expand');
const loop = items().find(row => row.textContent.includes('While'));
loop.click();
key('ArrowLeft',true);
check(selected().getAttribute('aria-expanded') === 'false' &&
    !tree.textContent.includes('Binary %'), 'fold a selected branch recursively');
key('ArrowRight',true);
check(tree.textContent.includes('Binary %') && active().kind === 'While', 'expand that branch in one step');
filterNodes('BINARY %');
check(active().detail === '%' && selected().classList.contains('syntax-hit') &&
    tree.textContent.includes('Function gcd') && tree.textContent.includes('While') &&
    !tree.textContent.includes('Parameter a') && !tree.textContent.includes('Variable a'),
    'case-insensitive matching retains ancestors without unrelated nodes');
click('#syntax-copy');
await Promise.resolve();
check(written.length === 1 && written[0].includes('Binary % [unsigned] @ 0x1001f55\n  left  Variable a #') &&
    written[0].includes('\n  right  Variable b #') && !written[0].includes('While'),
    'copy the complete filtered subtree with relative indentation');
filterNodes('while binary %');
check(!items().length && el('syntax-copy').disabled && el('syntax-source').disabled &&
    !tree.hasAttribute('aria-activedescendant'), 'no stale action for an empty result');
click('#syntax-path');
check(active().detail === '%' && tree.textContent.includes('Variable a') &&
    !tree.textContent.includes('Parameter a'), 'path matching combines terms across ancestors and keeps descendants');
denied = true;
click('#syntax-copy');
await Promise.resolve();
const output = el('syntax-output');
check(!output.hidden && output.value === written[0] && output.selectionStart === 0 &&
    output.selectionEnd === output.value.length && fits(), 'manual copy fallback when clipboard access fails');
denied = false;
click('#syntax-assembly');
check(!dialog.open && one('#assembly .active').textContent.includes('DIV') &&
    one('#source .active').textContent.includes('a % b;') && document.activeElement === one('#assembly .code'),
    'jump to the exact instruction and synchronize pseudocode');
click('#syntax');
check(active().at === '0x1001f55' && !field.value && output.hidden, 'reopen from the linked instruction');
click('#syntax-close');
click('[data-layout=source]');
const percent = all('#source .Punctuation').find(node => node.textContent === '%');
percent.click();
click('#syntax');
check(active().kind === 'Binary' && active().detail === '%', 'prefer the selected operator when several nodes share an address');
click('#syntax-assembly');
check(el('assembly').offsetHeight && one('#assembly .active').textContent.includes('DIV'),
    'reveal a hidden destination pane');
click('#sync');
click('[data-layout=assembly]');
click('#syntax');
filterNodes('Binary %');
key('Enter');
check(!dialog.open && percent.classList.contains('marked') && !one('#assembly .active') &&
    document.activeElement === one('#source .code'), 'Enter opens the exact source token and respects disabled sync');

const original = entries[0].nodes;
entries[0].nodes = [original[0],...Array.from({length:411},(_,i) => ({
    depth:1,kind:'Text',role:'body',detail:'測試 <img> ' + i,type_name:'',at:null,variable:null
})),{depth:1,kind:'Truncated',role:'body',detail:'node limit',type_name:'',at:null,variable:null}];
click('#syntax');
check(items().length === 200 && !tree.querySelector('img') && tree.textContent.includes('測試 <img>') &&
    fits(), 'page the DOM and treat labels as literal text');
click('#syntax-pages button:last-child');
check(selected().dataset.node === '200' && document.activeElement === tree, 'page forward and focus its first node');
key('End');
check(active().kind === 'Truncated' && tree.textContent.includes('node limit') &&
    selected().getAttribute('aria-posinset') === '412', 'reach the truncation marker on the last page');
key('ArrowLeft');
check(selected().dataset.node === '0', 'return to an ancestor on a different page');
click('#syntax-collapse');
click('#syntax-copy');
await Promise.resolve();
check(written.at(-1).startsWith('Function gcd [unsigned] @ 0x1001f40\n  body  Text') &&
    written.at(-1).endsWith('  body  Truncated node limit\n'), 'copy a collapsed tree across page boundaries');
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'main').listing.at; });
check(!dialog.open && el('name').textContent === 'main', 'navigation closes the old tree');
entries[0].nodes = original;
click('#syntax');
check(el('syntax-title').textContent.includes('main') && tree.textContent.includes('Call gcd'),
    'rebuild the tree for the new function');
click('#syntax-close');
entries[current].nodes = [];
entries[current].source = {Refused:{refusal:{message:'No source available'}}};
click('#syntax');
check(!items().length && el('syntax-warning').textContent === 'No source available' &&
    el('syntax-copy').disabled && el('syntax-assembly').disabled, 'show a refusal without stale nodes or actions');
"""
