"""Verify exact name, number and operator highlights in the offline listing."""

CHECKS = r"""
const bar = el('occurrences'), position = el('occurrence-count'), next = el('occurrence-next');
const currentWord = () => one('#panes .occurrence-current');
const words = () => all('#panes .occurrence');
const named = (scope,name) => all(scope + ' .Name').filter(node => node.textContent === name);
const original = one('#source .code').textContent;
check(bar.hidden && !words().length, 'no word selected initially');
const registers = named('#assembly','RBP');
registers[0].click();
check(registers.length > 1 && words().length === registers.length && words().every(node => registers.includes(node)) &&
      currentWord() === registers[0] && position.textContent === '1 / ' + registers.length, 'all exact register uses');
press('b',true);
check(currentWord() === registers.at(-1) && currentWord().closest('.active'), 'previous wraps to last occurrence');
press('n',true);
check(currentWord() === registers[0] && !bar.hidden && bar.getBoundingClientRect().right <= innerWidth,
      'next wraps to first occurrence and controls fit');
click('#assembly .Keyword');
check(bar.hidden && !words().length && one('#assembly .active'), 'ordinary line selection clears the word');

const locals = named('#source','a');
locals[0].click();
check(words().length === locals.length && words().every(node => node.dataset.local === locals[0].dataset.local),
      'temporary local highlights use the chosen identity');
click('#highlights');
click('#highlight-apply');
click('#highlights-close');
const pinned = getComputedStyle(locals[0]).backgroundColor;
click('#find-code');
el('find-text').value = 'a % b';
el('find-text').dispatchEvent(new Event('input'));
const loop = one('#source [data-line="2"] .fold');
loop.click();
check(one('#source [data-line="3"]').hidden, 'the second use is in a collapsed block');
click('#occurrence-next');
check(currentWord() === locals[1] && !currentWord().closest('.row').hidden &&
      loop.getAttribute('aria-expanded') === 'true', 'stepping reveals folded uses');
check(String(Array.from(CSS.highlights.get('find-current'))[0]) === 'a % b' &&
      getComputedStyle(currentWord()).backgroundColor === pinned, 'keep find ranges and pinned colors while moving');
click('#find-close');
press('Escape');
check(!words().length && bar.hidden && getComputedStyle(locals[0]).backgroundColor === pinned &&
      one('#source .code').textContent === original, 'clear temporary marks independently of code and pins');

const symbol = named('#source','gcd')[0];
symbol.click();
check(words().length === 2 && words().every(node => node.dataset.highlightKey === symbol.dataset.highlightKey),
      'symbol in both panes');
click('[data-layout=source]');
check(words().length === 1 && next.disabled && currentWord() === symbol, 'exclude hidden panes');
click('[data-layout=both]');
click('#occurrence-next');
check(currentWord().closest('#assembly') && !next.disabled, 'step across visible panes');
click('[data-layout=source]');
check(bar.hidden && !words().length, 'hide the pane holding the active occurrence');
click('[data-layout=both]');
await navigate(() => { location.hash = '#' + entries.find(e => e.listing.name === 'main').listing.at; });
const link = named('#source','gcd').find(node => node.href);
await navigate(() => link.click());
check(el('name').textContent === 'gcd' && bar.hidden && !words().length, 'ordinary symbol links still navigate');

const signs = text => all('#source .Punctuation').filter(node => node.textContent === text);
const assignments = signs('=');
signs('!=')[0].click();
check(words().length === 1 && currentWord().textContent === '!=' && next.disabled &&
      one('#assembly .active').textContent.includes('CMP'), 'a comparison is one linked operator');
assignments[0].click();
check(assignments.length === 3 && words().length === 3 && words().every(node => assignments.includes(node)) &&
      position.textContent === '1 / 3', 'include the initializer and both assignments, excluding the comparison');
press('n',true);
check(currentWord() === assignments[1] && currentWord().closest('.row').dataset.line === '4',
      'step from a declaration into the loop body');
press('b',true);
check(currentWord() === assignments[0] && one('#source .code').textContent === original,
      'return to the same operator without changing the source text');
signs('%')[0].click();
check(words().length === 1 && currentWord().dataset.at === '0x1001f55' &&
      one('#assembly .active').textContent.includes('DIV'), 'preserve the precise remainder origin');
click('#source [data-bracket]');
check(bar.hidden && one('.picked') && one('.partner'), 'bracket clicks still navigate pairs');

// Equal spelling can represent another local, a literal, or a differently typed token.
const local = JSON.parse(named('#source','a')[0].dataset.local);
const sample = {text:'',spans:[]};
function emit(text,ink,about) {
    const from = encoder.encode(sample.text).length;
    sample.text += text;
    sample.spans.push({from,to:encoder.encode(sample.text).length,ink,about});
    sample.text += ' ';
}
emit('a','Name',{LocalName:{local}});
emit('a','Name',{LocalName:{local:{...local,set_at:'0x1234'}}});
emit('a','Name',{LocalName:{local}});
emit('0xabc','Number');
emit('0xabc0','Number');
emit('0xabc','Name');
emit('0xABC','Number');
emit('0xabc','Number');
sample.text += '\n'.repeat(401);
emit('0xabc','Number');
click('[data-layout=source]');
panes[0] = pane('source',sample,'');
const repeated = named('#source','a');
repeated[0].click();
check(words().length === 2 && !repeated[1].classList.contains('occurrence'), 'separate same-spelling locals');
click('#source .Number');
check(words().length === 2 && position.textContent === '1 / 3' &&
      words().every(node => node.textContent === '0xabc' && node.classList.contains('Number')),
      'numbers match entire tokens exactly and count following pages');
click('#occurrence-next');
check(currentWord() === words()[1] && position.textContent === '2 / 3', 'separate two occurrences on one line');
press('n',true);
check(currentWord().closest('.row').dataset.line === '402' && position.textContent === '3 / 3',
      'next displays the page with the offscreen match');
click('#occurrence-prev');
check(currentWord() === words()[1] && position.textContent === '2 / 3', 'previous rebuilds the earlier page');
click('#source .paging button:last-child');
check(bar.hidden && !words().length, 'manual paging clears the old selection');

sample.text = '';
sample.spans = [];
emit('/* 測試 >>= += != */','Comment');
emit('"🦀 >>= += !="','Text');
emit('>>=','Comment');
emit('>>=','Text');
for (const sign of ['>>','>>=','>','>=','=','>>=','+=','++','+','!=','!','==',';']) emit(sign,'Punctuation');
sample.text += '\n'.repeat(401);
emit('>>=','Punctuation');
const snapshot = JSON.stringify(sample);
panes[0] = pane('source',sample,'');
const shifts = signs('>>=');
shifts[0].click();
check(words().length === 2 && words().every(node => shifts.includes(node)) && position.textContent === '1 / 3',
      'ignore comment and string contents, including a literal with identical spelling');
click('#occurrence-next');
check(currentWord() === shifts[1], 'distinguish two shift assignments on the same row');
press('n',true);
check(currentWord().closest('.row').dataset.line === '402' && currentWord().textContent === '>>=',
      'find the exact compound operator on another page');
press('b',true);
check(currentWord() === signs('>>=')[1] && JSON.stringify(sample) === snapshot &&
      all('#source .row').map(row => row.textContent).join('\n') === sample.text.split('\n').slice(0,400).join('\n'),
      'page back without mutating UTF-8 byte offsets, text or token boundaries');
for (const sign of ['>','>>','=','+','++','+=','!','!=','==']) {
    const token = signs(sign)[0];
    token.click();
    check(words().length === 1 && currentWord() === token && next.disabled, 'whole operator ' + sign);
}
signs(';')[0].click();
check(bar.hidden && !words().length, 'ignore punctuation delimiters');
click('#source .Comment');
check(bar.hidden && !words().length, 'a comment does not select an operator');
click('#source .Text');
check(bar.hidden && !words().length, 'a string does not select an operator');
"""
