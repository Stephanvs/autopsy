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

// Use real decoded Name spans with byte offsets, including a symbol link and
// two different components with the same spelling inside one token.
sample.text = '';
sample.spans = [];
const main = entries.find(entry => entry.listing.name === 'main').listing.at;
emit('A::B::C','Name',{Name:{at:'0x6000'}});
sample.spans.at(-1).at = '0x6000';
sample.text += '\n';
emit('X::B::B','Name',{Name:{at:'0x6001'}});
emit('B','Name');
emit('X::BB','Name');
emit('A::b::C','Name');
sample.text += '\n';
emit('🦀::Ω::B','Name',{Name:{at:main}});
emit('Ω::Z','Name');
emit('Y::B','Comment');
emit('B','Text');
sample.text += '\n'.repeat(401);
emit('slow::B','Name');
const qualified = JSON.stringify(sample);
panes[0] = pane('source',sample,'');
panes[1] = pane('assembly',{text:'B::target',spans:[{ink:'Name',from:0,to:9}]},'');
const pieces = () => Array.from(CSS.highlights.get('name-part') ?? []);
const activePiece = () => Array.from(CSS.highlights.get('name-part-current') ?? [])[0];
function altClick(node,offset,drag=false) {
    node.scrollIntoView({block:'center',inline:'center'});
    const range = new Range(), box = node.closest('.code');
    range.setStart(node.firstChild,offset);
    range.setEnd(node.firstChild,offset+1);
    const rect = range.getBoundingClientRect();
    const point = {clientX:rect.left+rect.width/2,clientY:rect.top+rect.height/2,altKey:true,
        pointerId:3,pointerType:'mouse',bubbles:true,cancelable:true};
    node.dispatchEvent(new PointerEvent('pointerdown',point));
    // Whole-line selection holds pointer capture on the code pane until release.
    if (drag) box.dispatchEvent(new PointerEvent('pointermove',{...point,clientX:point.clientX+10}));
    box.dispatchEvent(new PointerEvent('pointerup',point));
    box.dispatchEvent(new MouseEvent('click',point));
}
const first = named('#source','A::B::C')[0], pair = named('#source','X::B::B')[0];
first.click();
check(words().length === 1 && currentWord() === first && first.title.includes('Alt+click'),
      'plain click still selects the complete qualified name');
click('#highlights');
click('#highlight-apply');
click('#highlights-close');
const pin = first.dataset.highlight;
click('#find-code');
el('find-text').value = 'A::B::C';
el('find-text').dispatchEvent(new Event('input'));
const searchHit = Array.from(CSS.highlights.get('find-current'))[0];
altClick(first,3);
check(!words().length && position.textContent === '1 / 6' && pieces().length === 5 &&
      pieces().every(range => String(range) === 'B') && activePiece().startContainer === first.firstChild &&
      window.getSelection().isCollapsed, 'Alt-click a complete component without marking separators or substrings');
check(pin && first.dataset.highlight === pin && Array.from(CSS.highlights.get('find-current'))[0] === searchHit &&
      String(searchHit) === 'A::B::C', 'component highlighting preserves pins and find ranges');
check(getComputedStyle(first,'::highlight(name-part-current)').textDecorationStyle === 'double' &&
      getComputedStyle(pair,'::highlight(name-part)').backgroundColor === 'rgb(255, 228, 152)' &&
      CSS.highlights.get('name-part-current').priority < CSS.highlights.get('find-current').priority,
      'underline pinned components, color ordinary names, and keep search results on top');
click('#find-close');
press('n',true);
check(activePiece().startContainer === pair.firstChild && activePiece().startOffset === 3 &&
      position.textContent === '2 / 6', 'step across qualified symbol identities');
press('n',true);
check(activePiece().startOffset === 6 && position.textContent === '3 / 6', 'step to a repeated part of a name');
click('[data-layout=both]');
check(position.textContent === '3 / 7' && pieces().length === 6 && activePiece().startOffset === 6,
      'include assembly and keep the selected component after a layout change');
altClick(first,3,true);
check(!window.getSelection().isCollapsed && activePiece().startOffset === 6,
      'retain whole-line Alt-drag even when it starts and ends on the same component');
window.getSelection().removeAllRanges();
const unicodeLink = named('#source','🦀::Ω::B')[0], previousHash = location.hash;
altClick(unicodeLink,4);
check(unicodeLink.href && location.hash === previousHash && pieces().length === 2 &&
      pieces().every(range => String(range) === 'Ω') && position.title.startsWith('Ω'),
      'Alt-click the correct Unicode component after a surrogate pair without following the link');
altClick(unicodeLink,7);
check(position.textContent === '5 / 7', 'target the final component of the same symbol link');
press('n',true);
check(activePiece().startContainer.parentNode.textContent === 'slow::B' && position.textContent === '6 / 7',
      'step to a name component on the next page');
press('n',true);
check(activePiece().startContainer.parentNode.closest('#assembly') && position.textContent === '7 / 7',
      'step into the other pane');
press('n',true);
check(activePiece().startOffset === 3 && position.textContent === '1 / 7' && JSON.stringify(sample) === qualified,
      'wrap to a rebuilt page without changing UTF-8 data');
press('Escape');
check(!pieces().length && !activePiece() && bar.hidden && named('#source','A::B::C')[0].dataset.highlight === pin,
      'clear temporary component ranges independently of the pin');
await navigate(() => named('#source','🦀::Ω::B')[0].click());
check(el('name').textContent === 'main', 'a plain qualified symbol link still navigates');
"""
