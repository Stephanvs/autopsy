"""Browser checks for in-function text search in standalone HTML reports."""

CONTROLS = r"""
const findText = el('find-text'), findBar = el('find-bar'), findCount = el('find-count');
function find(value) {
    findText.value = value;
    findText.dispatchEvent(new Event('input'));
}
function findKey(key,shiftKey=false) {
    findText.dispatchEvent(new KeyboardEvent('keydown',{key,shiftKey,bubbles:true,cancelable:true}));
}
const markedText = () => Array.from(CSS.highlights.get('find-all') ?? []);
const currentRange = () => Array.from(CSS.highlights.get('find-current') ?? [])[0];
const currentLine = () => currentRange()?.startContainer.parentElement.closest('.row');
"""

CHECKS = CONTROLS + r"""
check(findBar.hidden && el('find-code').getAttribute('aria-expanded') === 'false', 'find is closed initially');
const sourceText = one('#source .code').textContent;
search('gcd');
press('f',true);
check(!findBar.hidden && document.activeElement === findText && el('find-next').disabled,
      'Alt+F opens find in the current function');
find('a % b;');
check(findCount.textContent === '1 / 1' && String(currentRange()) === 'a % b;' &&
      currentRange().startContainer !== currentRange().endContainer,
      'find text spanning several syntax tokens');
const percentToken = all('#source span').find(s => s.textContent === '%');
percentToken.click();
check(one('#assembly .active')?.textContent.includes('DIV') && currentLine().classList.contains('active'),
      'search highlights preserve instruction synchronization');
click('#source .local');
check(all('#source .marked').length > 1, 'local highlighting still works');
click('#source [data-bracket]');
check(one('.picked') && one('.partner'), 'bracket pairing still works');
find('WHILE');
check(String(currentRange()) === 'while', 'ignore case initially');
click('#find-case');
check(findCount.textContent === 'No matches' && !currentRange() && !markedText().length &&
      el('find-next').disabled && el('find-prev').disabled, 'case toggle removes nonmatching ranges');
click('#find-case');
find('cmp');
check(currentLine().closest('#assembly') && String(currentRange()) === 'CMP',
      'find in assembly from the split layout');
click('[data-layout=source]');
check(!markedText().length && findCount.textContent === 'No matches', 'exclude the hidden assembly pane');
click('[data-layout=assembly]');
check(markedText().length && !currentRange(), 'changing layout updates marks without moving the caret');
click('#find-next');
check(String(currentRange()) === 'CMP', 'step from an updated layout');
const byteText = all('#assembly .bytes').map(n => n.textContent).sort((a,b) => b.trim().length-a.trim().length)[0];
find(byteText);
check(!markedText().length, 'ignore hidden bytes and their column padding');
click('#bytes');
check(markedText().some(range => range.startContainer.parentElement.closest('.bytes')),
      'show matching byte text as soon as the column appears');
click('#bytes');
check(!markedText().length && !one('.bytes').offsetWidth, 'hide byte matches again');
click('[data-layout=both]');
find('a % b;');
findKey('/');
findKey('j');
findKey('k');
check(document.activeElement !== el('query') && !location.hash, 'find input does not run sidebar shortcuts');
findKey('Escape');
check(findBar.hidden && !currentRange() && !markedText().length && el('query').value === 'gcd' &&
      document.activeElement === el('find-code'), 'Escape closes only find and restores focus');
check(one('#source .code').textContent === sourceText, 'search never changes the rendered code');
search('main');
await navigate(() => click('.item'));
click('#find-code');
find('gcd');
const callee = all('#source a').find(node => node.textContent === 'gcd');
check(markedText().some(range => callee.contains(range.startContainer)), 'highlight a working link');
await navigate(() => callee.click());
check(el('name').textContent === 'gcd' && markedText().length && markedText().every(r => r.startContainer.isConnected),
      'replace highlights when following links to another function');
find('');
check(findCount.textContent === '' && !markedText().length && el('find-next').disabled,
      'empty text clears matches');
const regex = el('find-regex');
const expression = String.raw`\b(a|b)\s+%\s+[a-z]{1};$`;
find(expression);
check(regex.getAttribute('aria-pressed') === 'false' && !markedText().length, 'regular expressions are opt-in');
regex.click();
check(regex.getAttribute('aria-pressed') === 'true' && document.activeElement === findText &&
      String(currentRange()) === 'a % b;' && findCount.textContent === '1 / 1',
      'match groups, word boundaries, character classes and repeated whitespace across syntax spans');
find('^ +(?:WHILE|IF) +\\(');
check(String(currentRange()).trim() === 'while (', 'case-insensitive grouping and line anchors');
click('#find-case');
check(findCount.textContent === 'No matches' && !markedText().length, 'respect match case for regexes');
find('C[A-Z]{1,2}P\\b');
check(currentLine().closest('#assembly') && String(currentRange()) === 'CMP', 'bounded repeat in assembly');
click('[data-layout=source]');
check(!markedText().length && findCount.textContent === 'No matches', 'regex search excludes hidden panes');
click('#find-case');
find('a.*?;');
check(String(currentRange()) === 'a % b;', 'lazy repetition stops at the first viable endpoint');
find('^|$|\\b');
check(findCount.textContent === 'No matches' && !markedText().length && el('find-next').disabled,
      'ignore zero-width matches without looping');
find('(?:a?)*%');
check(String(currentRange()) === '%', 'empty loops do not prevent consuming matches');
for (const invalid of ['[a-', '(', 'a{3,2}', 'a**', '(?=a)', '(a)\\1']) {
    find(invalid);
    check(findCount.textContent === 'Invalid regex' && findText.getAttribute('aria-invalid') === 'true' &&
          el('find-next').disabled && !currentRange() && !markedText().length, 'reject unsupported pattern ' + invalid);
}
find('(ab{90}){90}');
check(findCount.textContent === 'Too complex' && findBar.scrollWidth <= findBar.clientWidth,
      'bound compiled pattern expansion and fit the error');
find('return\\s+a;');
check(!findText.hasAttribute('aria-invalid') && String(currentRange()) === 'return a;',
      'a corrected regex clears the warning and restores navigation');
regex.click();
check(!markedText().length && findText.value === 'return\\s+a;', 'switch back to literal text without rewriting it');
"""

LONG = CONTROLS + r"""
click('[data-layout=source]');
click('#find-code');
find('}(]');
check(findBar.scrollWidth <= findBar.clientWidth && findText.clientWidth > 60, 'find bar fits narrow screens');
check(findCount.textContent === '1 / 405' && markedText().length === 400 &&
      markedText().every(r => String(r) === '}(]'), 'literal punctuation across bracket spans and pages');
findKey('Enter',true);
check(findCount.textContent === '405 / 405' && currentLine().dataset.line === '405' &&
      markedText().length === 5 && document.activeElement === findText, 'wrap backward to the final page');
findKey('Enter');
check(currentLine().dataset.line === '1' && markedText().length === 400, 'wrap forward to the first page');
click('#find-next');
check(currentLine().dataset.line === '2', 'next match button');
click('#find-prev');
check(currentLine().dataset.line === '1', 'previous match button');
click('#source .paging button:last-child');
check(markedText().length === 5 && !currentRange(), 'manual paging refreshes visible matches only');
find('測試');
check(String(currentRange()) === '測試' && currentLine().dataset.line === '406', 'Unicode text on the final line');
click('#source .paging button:first-child');
check(!markedText().length, 'drop ranges that left the page');
click('#find-next');
check(currentLine().dataset.line === '406', 'a single match can bring its page back');
click('#find-regex');
find('\\p{L}{2}$');
await new Promise(resolve => setTimeout(resolve,30));
check(String(currentRange()) === '測試' && currentLine().dataset.line === '406',
      'Unicode property classes find the last line after yielding');
find('^\\}\\(\\]$');
await new Promise(resolve => setTimeout(resolve,30));
findKey('Enter',true);
check(findCount.textContent === '405 / 405' && currentLine().dataset.line === '405',
      'regex navigation wraps to the final page');
click('#find-close');
check(findBar.hidden && !markedText().length, 'close removes highlights');
"""

LIMITS = CONTROLS + r"""
click('[data-layout=source]');
click('#find-code');
find('a');
check(findCount.textContent === '1 / 4096+' && markedText().length === 4096 && findCount.title,
      'bound highlights and disclose truncation');
find('a'.repeat(257));
check(findCount.textContent === 'Too long' && !markedText().length, 'reject oversized queries');
find('last row');
check(findCount.textContent === 'Searching…' && el('find-next').disabled, 'yield during long searches');
find('a');
await new Promise(resolve => setTimeout(resolve,30));
check(findCount.textContent === '1 / 4096+' && currentLine().dataset.line === '1',
      'a new query cancels the previous search');
find('last row');
click('#find-close');
await new Promise(resolve => setTimeout(resolve,30));
check(!markedText().length && findCount.textContent === '', 'closing cancels pending scans');
click('#find-code');
await new Promise(resolve => setTimeout(resolve,30));
check(String(currentRange()) === 'last row' && currentLine().dataset.line === '2101',
      'resume a fresh search through all batches');
click('#find-regex');
find('(a+)+b');
check(findCount.textContent === 'Searching…', 'an ambiguous non-match can finish its long line and yield');
find('a{0,99}b');
check(findCount.textContent === 'Too complex' && !markedText().length,
      'cap work per row and discard a partial scan');
find('^a+');
await new Promise(resolve => setTimeout(resolve,120));
check(String(currentRange()) === 'a'.repeat(4097) && findCount.textContent === '1 / 1',
      'a simpler greedy repeat still finds the entire long row');
find('a');
check(findCount.textContent === '1 / 4096+' && markedText().length === 4096,
      'cap regex highlights at the same limit as literal matches');
"""

EXTRA_PROBES = {"find-long": ("find-long", LONG, "390,844"), "find-limit": ("find-limit", LIMITS)}
