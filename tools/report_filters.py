"""Browser checks for the three filterable result lists in the offline report."""

from report_share import STUBS

CHECKS = r"""
const namesOfRows = () => all('.item span:first-child').map(node => node.textContent);
function configure(match, action='keep', terms='single', delimiter=',', sensitive=false) {
    click('#filter-options');
    el('filter-match').value = match;
    el('filter-case').checked = sensitive;
    el('filter-action').value = action;
    el('filter-terms').value = terms;
    el('filter-terms').dispatchEvent(new Event('change'));
    el('filter-delimiter').value = delimiter;
    click('#filter-apply');
}
search('Co');
check(all('.item mark').some(m => m.textContent === 'co'), 'mark matches in the original spelling');
click('#filter-options');
check(el('filter-dialog').open && el('filter-dialog').scrollWidth <= el('filter-dialog').clientWidth,
      'filter settings fit the dialog');
el('filter-case').checked = true;
click('#filter-cancel');
check(all('.item').length === 2, 'cancel leaves both matches');
configure('prefix');
search('it');
check(!one('.item') && document.activeElement === el('query'), 'prefix excludes internal matches');
configure('exact','keep','single',',',true);
search('GCD');
check(!one('.item'), 'case sensitive exact match');
search('gcd');
check(namesOfRows().join() === 'gcd', 'exact field');
configure('word');
search('copy');
check(!one('.item'), 'underscore is part of a word');
configure('fuzzy');
search('ctwe');
check(namesOfRows().join() === 'copy_twice' && all('.item mark').map(m=>m.textContent).join('') === 'ctwe',
      'fuzzy match shows disjoint characters');
configure('glob');
search('c**?_t?ice');
check(namesOfRows().join() === 'copy_twice', 'wildcards match a whole field');
search('*[.*');
check(!one('.item'), 'regex punctuation stays literal');
search('?'.repeat(129));
check(!el('filter-message').hidden && !one('.item'), 'long wildcard refused');
configure('exact','exclude','any',';');
search(' gcd ; main ');
check(all('.item').length === 9 && !namesOfRows().includes('main') && !namesOfRows().includes('gcd'),
      'exclude any term with custom separator');
search('gcd;'.repeat(17));
check(!el('filter-message').hidden, 'term count bounded');
search('');
check(el('filter-message').hidden && all('.item').length === 11, 'empty input restores all rows');
configure('exact','mark');
search('classify');
check(all('.item').length === 11 && one('.filter-hit span').textContent === 'classify' &&
      el('total').textContent === '1 / 11', 'highlight in place with accurate total');
const move = key => el('query').dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true}));
await navigate(() => move('Enter'));
check(el('name').textContent === 'classify' && el('next').disabled && el('prev').disabled,
      'enter jumps to the first highlighted match');
configure('contains','mark','any');
search('gcd,main');
await navigate(() => move('ArrowDown'));
check(el('name').textContent === 'main' && all('.item').length === 11 && el('next').disabled,
      'skip nonmatching rows while keeping them visible');
await navigate(() => move('ArrowUp'));
check(el('name').textContent === 'gcd' && el('prev').disabled, 'previous highlighted match');
search('no-such-result');
move('Enter');
check(el('next').disabled && el('prev').disabled && el('name').textContent === 'gcd',
      'no navigation without a highlighted result');
configure('exact','mark');
click('#strings');
search('%s%s');
check(all('.use').length === 1 && one('.use mark').textContent === '%s%s', 'string use matches by default');
configure('contains','keep','all','|');
search('copy_twice|%s%s');
check(all('.use').length === 1 && all('.use mark').length === 2, 'terms can match different fields');
click('#imports');
configure('exact','keep','all',',',true);
search('snprintf,GLIBC_2.2.5,libc.so.6,copy_twice');
check(all('.import').length === 2, 'exact import, version, library and caller');
search('snprintf,glibc_2.2.5');
check(!one('.import'), 'import version keeps case');
search('snprintf');
await navigate(() => click('.import mark'));
check(el('name').textContent === 'copy_twice' && one('#assembly .active .marked')?.textContent === 'snprintf',
      'matched text still links to the call site');
click('#names');
search('gcd');
check(one('.filter-hit span').textContent === 'gcd', 'each list keeps its own options');
click('#filter-options');
click('#filter-reset');
click('#filter-apply');
search('GC');
check(namesOfRows().join() === 'gcd' && !one('.filter-hit'), 'reset restores case-insensitive substring search');

function addRule(key, match, text) {
    click('#filter-add');
    const [column,kind,value] = el('filter-conditions').lastChild.children;
    column.value = key;
    kind.value = match;
    value.value = text;
    return {column,kind,value};
}
search('copy_twice');
const copyAddress = one('.item small').textContent;
search('');
click('#filter-options');
const firstRule = addRule('name','prefix',' ');
check(document.activeElement === firstRule.column && el('filter-combine').parentElement.hidden,
      'focus the new column and hide the unused combination selector');
click('#filter-apply');
check(el('filter-dialog').open && document.activeElement === firstRule.value, 'reject blank conditions');
firstRule.value.value = 'co';
const addressRule = addRule('at','glob','?'.repeat(129));
click('#filter-apply');
check(el('filter-dialog').open && !addressRule.value.validity.valid, 'bound column wildcard patterns');
addressRule.kind.value = 'exact';
addressRule.value.value = copyAddress;
click('#filter-apply');
check(namesOfRows().join() === 'copy_twice' && el('total').textContent === '1 / 11' &&
      el('filter-options').dataset.count === '2', 'require name and address without a quick query');
check(all('.item mark').map(node => node.textContent).join() === 'co,' + copyAddress,
      'underline each rule in its own column');
click('#filter-options');
click('#filter-conditions > div:last-child button');
check(document.activeElement === el('filter-add') && el('filter-combine').parentElement.hidden,
      'removing a rule preserves focus');
addRule('name','exact','gcd');
el('filter-combine').value = 'any';
click('#filter-apply');
check(namesOfRows().join() === 'gcd,countdown,copy_twice', 'either condition can match the same column');
search('gcd');
check(namesOfRows().join() === 'gcd', 'intersect quick search and column rules');
search('main');
check(!one('.item'), 'quick search cannot bypass column rules');
search('');
click('#sort');
click('#sort-apply');
check(namesOfRows().join() === 'copy_twice,countdown,gcd', 'sort the matching subset');
click('#filter-options');
for (let i=0; i<6; i++) addRule('name','contains','x');
check(el('filter-add').disabled && el('filter-dialog').scrollWidth <= el('filter-dialog').clientWidth,
      'eight rules fit the dialog and prevent further additions');
click('#filter-cancel');
check(el('filter-options').dataset.count === '2', 'discard uncommitted rules');
click('#imports');
click('#filter-options');
click('#filter-reset');
addRule('symbol','exact','copy_twice');
click('#filter-apply');
check(!one('.import'), 'import name does not match the caller');
click('#filter-options');
one('#filter-conditions select').value = 'name';
addRule('symbol','exact','snprintf');
addRule('version','exact','GLIBC_2.2.5');
click('#filter-apply');
check(all('.import').length === 2 && all('.import mark').length === 4,
      'combine caller, symbol and hidden version without marking unrelated cells');
click('#strings');
click('#filter-options');
click('#filter-reset');
addRule('text','contains','%s%s');
addRule('name','glob','copy*');
el('filter-action').value = 'mark';
click('#filter-apply');
check(all('.use').length > 1 && all('.use.filter-hit').length === 1 &&
      one('.use.filter-hit span').textContent === '"%s%s"', 'highlight string uses by literal and caller');
click('#filter-options');
click('#filter-reset');
click('#filter-apply');
check(!el('filter-options').hasAttribute('data-count') && !one('.filter-hit'), 'reset removes column rules');
click('#names');
check(namesOfRows().join() === 'copy_twice,countdown,gcd', 'per-list filters survive another list reset');

const savedList = el('filter-saved-list'), savedName = el('filter-save-name'), quick = el('filter-search');
const savedLabel = '兩個 <img> functions';
function openSaved() {
    click('#filter-options');
    click('#filter-saved summary');
}
function saveAs(name) {
    savedName.value = name;
    savedName.dispatchEvent(new Event('input'));
    click('#filter-save');
}
search('gcd | countdown');
openSaved();
check(savedList.disabled && el('filter-load').disabled && el('filter-delete').disabled,
      'saved filter list initially empty');
saveAs('   ');
check(savedList.disabled && document.activeElement === savedName, 'reject a blank filter name');
saveAs('x'.repeat(49));
check(savedList.disabled && el('filter-save-status').textContent.includes('48'), 'bound filter names');
el('filter-terms').value = 'any';
el('filter-terms').dispatchEvent(new Event('change'));
el('filter-delimiter').value = '|';
el('filter-case').checked = true;
el('filter-match').value = 'exact';
el('filter-action').value = 'mark';
quick.value = 'gcd|'.repeat(17);
saveAs('Too many terms');
check(savedList.disabled && el('filter-save-status').textContent.includes('16 terms'),
      'saved searches use the same validation as quick search');
quick.value = 'x'.repeat(4097);
saveAs('Too long');
check(savedList.disabled && document.activeElement === quick, 'bound the size of saved search text');
quick.value = 'gcd | countdown';
saveAs('  ' + savedLabel + ' ');
check(savedList.value === savedLabel && !one('#filter-saved img') &&
      el('filter-dialog').scrollWidth <= el('filter-dialog').clientWidth, 'save a named filter as literal text');
quick.value = 'main';
one('#filter-conditions input').value = 'ma';
el('filter-action').value = 'keep';
click('#filter-apply');
check(namesOfRows().join() === 'main', 'apply edits after saving a snapshot');
openSaved();
click('#filter-load');
check(quick.value === 'gcd | countdown' && el('filter-match').value === 'exact' &&
      el('filter-case').checked && el('filter-terms').value === 'any' && el('filter-delimiter').value === '|' &&
      el('filter-combine').value === 'any' && one('#filter-conditions input').value === 'co',
      'restore quick search, terms, case and independent column rules');
one('#filter-conditions input').value = 'changed';
saveAs('discarded');
click('#filter-cancel');
check(el('query').value === 'main' && namesOfRows().join() === 'main', 'cancel loading leaves the live filter alone');
openSaved();
check(savedList.options.length === 1 && savedList.value === savedLabel, 'cancel discards new saved filters');
click('#filter-load');
click('#filter-apply');
check(all('.filter-hit span').map(s => s.textContent).join() === 'countdown,gcd' &&
      el('total').textContent === '2 / 11', 'restore saved conditions after loading and editing them');
openSaved();
quick.value = 'copy_twice';
saveAs(savedLabel);
check(el('filter-save').textContent === 'Replace', 'require explicit replacement');
click('#filter-load');
check(quick.value === 'gcd | countdown', 'the first save attempt cannot overwrite an existing filter');
quick.value = 'copy_twice';
saveAs(savedLabel);
click('#filter-save');
quick.value = 'gcd';
click('#filter-apply');
openSaved();
click('#filter-load');
check(quick.value === 'copy_twice' && savedList.options.length === 1, 'replace one named snapshot');
click('#filter-delete');
check(savedList.disabled && el('filter-save-status').textContent.includes('Cancel'), 'deletion is reversible');
click('#filter-cancel');
click('#imports');
openSaved();
check(savedList.disabled, 'separate saved filters by list');
saveAs(savedLabel);
click('#filter-apply');
click('#names');
openSaved();
click('#filter-load');
check(quick.value === 'copy_twice' && one('#filter-conditions select').value === 'name',
      'the same name in another list leaves the original intact');
click('#filter-delete');
click('#filter-apply');
openSaved();
check(savedList.disabled && one('.filter-hit span').textContent === 'copy_twice',
      'commit deletion without affecting the active filter');
for (let i=0; i<17; i++) saveAs('Filter ' + i);
check(savedList.options.length === 16 && el('filter-save-status').textContent.includes('16'),
      'limit saved filters per list');
click('#filter-cancel');
"""

RANGE_CHECKS = r"""
const namesOfRows = () => all('.item span:first-child').map(node => node.textContent);
const storageKey = id => 'gutted.filter.v1:' + location.pathname + ':' + id;
const stored = id => JSON.parse(localStorage.getItem(storageKey(id)));
const remember = el('filter-remember'), notice = el('filter-message');
const change = (control,value) => {
    control.value = value;
    control.dispatchEvent(new Event('change'));
};
function newRule(key,match,text) {
    click('#filter-options');
    click('#filter-reset');
    click('#filter-add');
    const [column,kind,value] = el('filter-conditions').lastChild.children;
    change(column,key);
    change(kind,match);
    value.value = text;
    return {column,kind,value};
}
const {column,kind,value} = newRule('at','between','');
check(kind.value === 'between' && el(value.getAttribute('aria-describedby')).textContent.includes('both ends'),
      'address ranges have an accessible inclusive hint');
change(column,'name');
check(kind.value === 'contains' && !kind.querySelector('[value=between]') && !value.hasAttribute('aria-describedby'),
      'switching to a text column removes numeric comparisons');
change(column,'at');
change(kind,'between');
for (const invalid of ['1','2..1','..1','0..-1','0..1..2','0..0x','0..18446744073709551616']) {
    value.value = invalid;
    click('#filter-apply');
    check(el('filter-dialog').open && document.activeElement === value && !value.validity.valid,
          'reject malformed range ' + invalid);
}
const content = one('#filter-dialog .content');
check(content.scrollWidth <= content.clientWidth && el('filter-apply').getBoundingClientRect().bottom <= innerHeight,
      'range fields fit and actions stay in the viewport');
const original = functions.slice(0,2).map(row => row.at);
functions[0].at = '0xfffffffffffffffe';
functions[1].at = '0xffffffffffffffff';
value.value = '18446744073709551615 .. 0xffffffffffffffff';
click('#filter-apply');
check(namesOfRows().join() === functions[1].name && one('.item small mark').textContent === functions[1].at,
      'adjacent 64-bit addresses remain distinct across decimal and hex');
newRule('at','between','0xfffffffffffffffe..18446744073709551615');
click('#filter-apply');
check(namesOfRows().join() === functions.slice(0,2).map(row => row.name).join(), 'include both endpoints');
search('gcd');
check(namesOfRows().join() === 'gcd' && !stored('names'), 'quick query intersects the range without opting in');
original.forEach((address,i) => { functions[i].at = address; });

newRule('at','min','0');
check(!remember.checked, 'remembering is off by default');
remember.checked = true;
el('filter-search').value = 'main';
click('#filter-apply');
const record = stored('names');
check(record.search === 'main' && record.conditions[0].match === 'min' && !('columnHits' in record),
      'persist applied settings and quick search without derived data');
check(namesOfRows().join() === 'main' && el('name').textContent === 'gcd' && el('filter-reveal'),
      'remembered filter keeps the selected function open');
click('#filter-reveal');
check(one('.item[aria-current] span').textContent === 'gcd' && all('.item').length === functions.length &&
      stored('names').search === 'main', 'temporarily reveal the selection without changing persistence');
click('#filter-reveal');
check(namesOfRows().join() === 'main', 'resume the same filter');
search('gcd');
search('a'.repeat(4097));
check(stored('names').search === 'gcd' && notice.textContent.includes('cannot be saved'),
      'an oversized edit preserves the last valid browser copy');
search('gcd');
check(notice.hidden && namesOfRows().join() === 'gcd', 'restoring the previous query clears the storage warning');
search('copy_twice');
check(stored('names').search === 'copy_twice', 'remember quick edits after opt-in');
click('#filter-options');
remember.checked = false;
click('#filter-cancel');
check(stored('names').search === 'copy_twice', 'cancel leaves the browser copy intact');

// Seed yet-unopened views to exercise the same restore path as reopening a report.
const use = indexStrings().find(row => row.text.includes('%s%s'));
localStorage.setItem(storageKey('strings'),JSON.stringify({...record,search:'copy_twice',
    conditions:[{key:'storage',match:'number',text:String(BigInt(use.storage))}]}));
click('#strings');
check(el('query').value === 'copy_twice' && all('.use').length === 1 &&
      one('.use small mark').textContent === use.storage, 'restore a search and typed storage rule together');
click('#filter-options');
check(remember.checked && all('#filter-conditions select')[1].value === 'number', 'show restored settings');
remember.checked = false;
click('#filter-apply');
check(!stored('strings') && stored('names').search === 'copy_twice', 'forget only the active view');
localStorage.setItem(storageKey('imports'),JSON.stringify({...record,
    conditions:[{key:'symbol',match:'between',text:'0..2'}]}));
click('#imports');
check(!notice.hidden && notice.textContent.includes('invalid') && all('.import').length === views.imports.rows.length,
      'invalid stored comparisons are ignored before compiling');
const imports = views.imports.rows, symbol = imports[0].symbol;
symbol.ordinal = '#7';
newRule('ordinal','between','#7..0x7');
click('#filter-apply');
check(all('.import').length === imports.filter(row => row.symbol === symbol).length && !stored('imports'),
      'match numeric import ordinals and remove the bad record on apply');
newRule('ordinal','max','0');
click('#filter-apply');
check(!one('.import'), 'absent ordinals do not equal zero');
imports[0].target = 'external:0x42';
newRule('target','number','66');
click('#filter-apply');
check(one('.import')?.title.includes('external:0x42'), 'compare the offset of a qualified target');
click('#names');
check(el('query').value === 'copy_twice' && namesOfRows().join() === 'copy_twice', 'restore each list separately');
click('#filter-options');
remember.checked = false;
click('#filter-apply');
check(!stored('names'), 'opt out removes browser state');

const setItem = Storage.prototype.setItem;
try {
    Storage.prototype.setItem = () => { throw new DOMException('Full','QuotaExceededError'); };
    click('#filter-options');
    remember.checked = true;
    el('filter-search').value = 'gcd';
    click('#filter-apply');
    check(!notice.hidden && notice.textContent.includes('this tab only') && namesOfRows().join() === 'gcd' &&
          !stored('names'), 'storage failure leaves filtering usable and reports the limitation');
} finally {
    Storage.prototype.setItem = setItem;
}
"""

REGEX_CHECKS = r"""
const names = () => all('.item span:first-child').map(node => node.textContent);
const find = el('filter-search'), match = el('filter-match'), warning = el('filter-message');
click('#filter-options');
match.value = 'regex';
match.dispatchEvent(new Event('change'));
check(el('filter-hint').textContent.includes('256'), 'explain expression limits');
find.value = '^(GCD|main)$';
el('filter-remember').checked = true;
click('#filter-apply');
check(names().join() === 'gcd,main' && all('.item mark').map(node => node.textContent).join() === 'gcd,main',
      'match alternatives without changing the displayed case');
const stored = () => JSON.parse(localStorage.getItem('gutted.filter.v1:' + location.pathname + ':names'));
for (const bad of ['[a', '(?=a)', 'a{700}', 'a'.repeat(257)]) {
    search(bad);
    check(!warning.hidden && !one('.item') && stored().search === '^(GCD|main)$',
        'invalid or excessive expressions do not replace a saved search ' + bad.length);
}
search('^$');
check(el('filter-reveal') && !one('.item') && stored().search === '^$', 'empty matches never select a row');
search('^c.p[y]\\w+');
check(names().join() === 'copy_twice' && one('.item mark').textContent === 'copy_twice',
      'character classes and repeated word characters');
click('#filter-options');
find.value = '^GCD$';
el('filter-case').checked = true;
el('filter-action').value = 'exclude';
click('#filter-apply');
check(names().length === 11, 'case sensitive exclusion');
search('^gcd$');
check(names().length === 10 && !names().includes('gcd'), 'exclude a name');
click('#filter-options');
find.value = '[';
click('#filter-apply');
check(el('filter-dialog').open && !find.validity.valid, 'keep invalid changes in the dialog');
find.value = '^[cm];^0x';
el('filter-terms').value = 'all';
el('filter-delimiter').value = ';';
el('filter-action').value = 'mark';
click('#filter-apply');
check(names().length === 11 && all('.filter-hit').length >= 3 &&
      all('.filter-hit').every(row => row.querySelectorAll('mark').length === 2),
      'separate terms match the name and address in a row');
click('#imports');
click('#filter-options');
click('#filter-add');
const [column,kind,value] = el('filter-conditions').lastChild.children;
column.value = 'version';
kind.value = 'regex';
value.value = '(';
click('#filter-apply');
check(el('filter-dialog').open && !value.validity.valid, 'refuse malformed column patterns');
value.value = '^GLIBC_2\\.2\\.5$';
find.value = 'snprintf';
click('#filter-apply');
check(all('.import').length === 2, 'regular expression against a hidden field and literal quick search');
click('#strings');
click('#filter-options');
match.value = 'regex';
find.value = '(%s){2}';
click('#filter-apply');
check(all('.use').length === 1 && one('.use mark').textContent === '%s%s', 'mark a matched part of a string');
const before = views.strings.rows[0].text;
views.strings.rows[0].text = 'a'.repeat(50000);
search('(a+)+b');
check(!warning.hidden && warning.textContent.includes('too complex') && !one('.use'),
      'excessive work clears all rows with a diagnostic');
views.strings.rows[0].text = before;
search('(%s){2}');
check(warning.hidden && all('.use').length === 1, 'a new query gets a fresh work budget');
"""

DISCARD_CHECKS = STUBS + r"""
const names = () => all('.item span:first-child').map(node => node.textContent);
const original = names(), tools = el('discard-tools'), total = el('total'), discard = el('discard');
const keyOn = (node,key) => !node.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true}));
const fits = () => [tools,one('.result-tools')].every(node => node.scrollWidth <= node.clientWidth);
check(tools.hidden && !discard.disabled && discard.getAttribute('aria-pressed') === 'false' &&
    !one('.item[role=button]') && fits(), 'normal results remain links until removal starts');
const active = one('.item[aria-current]');
active.focus();
check(keyOn(active,'Delete') && !tools.hidden && total.textContent === '10' && !one('.item[aria-current]') &&
    el('name').textContent === 'gcd' && one('.item') === document.activeElement && !location.hash,
    'delete a focused result without changing the open function');
click('#share');
check(scope.value === 'all' && scope.options[0].disabled, 'no current row to copy when removed');
toggle('at');
toggle('status');
click('#share-copy');
click('#share-csv');
const kept = original.slice(1);
check(written[0] === kept.join('\n') && await downloads[0].file.text() === ['Function',...kept].join('\r\n'),
    'the clipboard and CSV omit discarded rows and preserve result order');
click('#share-close');
click('#discard-undo');
check(tools.hidden && names().join() === original.join() && one('.item[aria-current]') === document.activeElement,
    'undo restores the active row and keyboard focus');
search('co');
const [drop,keep] = names();
discard.click();
check(one('.item').getAttribute('role') === 'button' && one('.item').getAttribute('aria-label').includes(drop) &&
    !tools.hidden && fits(), 'make removal explicit and reachable by keyboard');
click('.item span');
check(total.textContent === '1 / 10' && names().join() === keep && !location.hash &&
    el('query').value === 'co' && fits(), 'discard a matching row through its highlighted text');
check(keyOn(document.activeElement,'Escape') && !one('.item[role=button]') && el('query').value === 'co',
    'finish removing without clearing the filter');
await navigate(() => press('j'));
check(el('name').textContent === keep && el('prev').disabled && el('next').disabled,
    'navigation uses only the remaining filtered results');
search('');
click('#sort');
click('#sort-apply');
check(!names().includes(drop) && names().length === 10 && one('.item[aria-current] span').textContent === keep,
    'sorting keeps the removed row out of view and tracks the selected result');
discard.click();
const second = names()[0];
check(keyOn(one('.item'),' ') && names().length === 9 && !names().includes(second), 'remove another row by keyboard');
discard.click();
click('#discard-undo');
check(names().includes(second) && !names().includes(drop) && names().length === 10, 'undo most recent removal first');
keyOn(one('.item'),'Delete');
click('#discard-restore');
check(tools.hidden && original.every(name => names().includes(name)) && el('sort').classList.contains('sorted'),
    'restore all removed rows and keep the sort');
click('#filter-options');
click('#filter-add');
const [column,kind,value] = el('filter-conditions').lastChild.children;
column.value = 'name';
kind.value = 'exact';
value.value = 'gcd';
el('filter-action').value = 'mark';
el('filter-remember').checked = true;
click('#filter-apply');
const storage = 'gutted.filter.v1:' + location.pathname + ':names';
const before = localStorage.getItem(storage);
keyOn(one('.filter-hit'),'Delete');
check(total.textContent === '0 / 10' && !one('.filter-hit') && el('next').disabled && el('prev').disabled,
    'the cached column hits exclude removed rows');
check(before && localStorage.getItem(storage) === before, 'never write removals into saved filters');
click('#discard-undo');
check(total.textContent === '1 / 11' && one('.filter-hit span').textContent === 'gcd',
    'restore a highlighted match without reapplying filters');
"""

DISCARD_PAGES = r"""
const discard = el('discard'), tools = el('discard-tools'), total = el('total');
click('#strings');
search('測試');
const [first,second] = all('.use').map(link => link.hash);
discard.click();
all('.use')[1].click();
check(all('.use').length === 1 && one('.use').hash === first && total.textContent === '1 / 100' &&
    !one('#functions img'), 'drop one of two identically spelled strings by use, keeping the other inert');
click('#imports');
check(tools.hidden && total.textContent === '101' && discard.getAttribute('aria-pressed') === 'false',
    'a different list has independent removals and starts in navigation mode');
click('#functions .paging button:last-child');
const last = one('.import').hash;
discard.click();
check(one('.import').hash === last && all('.import').length === 1, 'enter removal mode without resetting the page');
click('.import');
check(total.textContent === '100' && !one('#functions .paging') && all('.import').at(-1) === document.activeElement,
    'the last row on a page falls back to the previous remaining row');
click('#discard-undo');
check(total.textContent === '101' && all('.import').length === 1 && one('.import').hash === last &&
    document.activeElement === one('.import'), 'undo returns to the restored page');
click('.import');
click('#strings');
search('測試');
check(one('.use').hash === first && all('.use').length === 1, 'return to the string list with its removal intact');
click('#discard-restore');
check(all('.use').map(link => link.hash).join() === [first,second].join() && el('query').value === '測試',
    'restore duplicates in place under the current query');
click('#imports');
check(total.textContent === '100' && !tools.hidden, 'restoring one list cannot restore a different list');
click('#names');
discard.click();
click('.item');
check(!one('.item') && total.textContent === '0' && el('share').disabled && el('next').disabled &&
    el('prev').disabled && !tools.hidden && !location.hash, 'an entirely removed list has no shareable results');
click('#discard-restore');
check(total.textContent === '1' && one('.item[aria-current]') && !el('share').disabled &&
    tools.hidden && !one('.item[role=button]'), 'restore all returns the final row to navigation mode');
"""

EXTRA_PROBES = {
    "filter-discard": ("functions", DISCARD_CHECKS),
    "filter-discard-narrow": ("functions", DISCARD_CHECKS, "390,844"),
    "filter-discard-pages": ("paged", DISCARD_PAGES, "390,844"),
    "filter-regex": ("functions", REGEX_CHECKS),
    "filter-regex-narrow": ("functions", REGEX_CHECKS, "390,844"),
    "filter-ranges": ("functions", RANGE_CHECKS),
    "filter-ranges-narrow": ("functions", RANGE_CHECKS, "390,844"),
}
