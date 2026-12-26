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
"""
