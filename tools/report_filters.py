"""Browser checks for the three filterable result lists in the offline report."""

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
"""
