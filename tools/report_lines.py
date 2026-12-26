"""Verify pseudocode numbering and whole-line selection on the offline sample."""

CHECKS = r"""
const source = one('#source .code'), asm = one('#assembly .code');
const rows = all('#source .row'), listing = all('#assembly .row');
const numbers = el('settings-line-numbers');
const numbered = row => !['none','normal'].includes(getComputedStyle(row,'::before').content);
const original = rows.map(row => row.textContent).join('\n');
check(rows.every((row,i) => numbered(row) && Number(row.dataset.line) === i+1) &&
    !numbered(listing[0]), 'number pseudocode from one and leave assembly alone');
click('#settings');
el('settings-query').value = 'line numbers';
el('settings-query').dispatchEvent(new Event('input'));
check(numbers.offsetWidth && numbers.checked, 'find line numbers in settings');
numbers.click();
click('#settings-cancel');
check(numbered(rows[0]), 'cancel restores the margin');
click('#settings');
check(numbers.checked, 'reopen with applied setting');
numbers.click();
click('#settings-apply');
check(!numbered(rows[0]) && rows[0].dataset.line === '1', 'hide numbers and keep row identity');
click('#source [data-bracket]');
check(el('status').textContent.startsWith('Line 1 '), 'matching brackets still report the line');
click('#settings');
click('#settings-reset-lines');
click('#settings-apply');
check(numbered(rows[0]) && source.textContent === rows.map(row => row.textContent).join(''),
    'reset restores the margin without changing the displayed text');

const selection = window.getSelection();
function countSelection() {
    document.dispatchEvent(new Event('selectionchange'));
    return el('selection-size').hidden ? '' : el('selection-size').textContent;
}
function pointer(node,type,altKey=true) {
    const box = node.getBoundingClientRect();
    return node.dispatchEvent(new PointerEvent(type,{
        clientX:box.left+10,clientY:box.top+box.height/2,altKey,bubbles:true,cancelable:true,
        pointerId:7,pointerType:'mouse'
    }));
}
function drag(first,last) {
    check(!pointer(first,'pointerdown'), 'take over Alt-drag');
    pointer(last,'pointermove');
    pointer(last,'pointerup');
}
check(pointer(rows[1],'pointerdown',false), 'ordinary drag stays native for character selection');
drag(rows[1],rows[2]);
check(selection.toString() === [rows[1],rows[2]].map(node => node.textContent).join('\n'),
    'select every character across syntax tokens without the numbers');
check(countSelection() === '4 addresses', 'count every distinct instruction behind selected pseudocode');
drag(rows[2],rows[0]);
check(selection.toString() === rows.slice(0,3).map(node => node.textContent).join('\n'),
    'drag backwards through the beginning of the page');
pointer(rows[0],'pointerdown');
check(countSelection() === '1 address', 'count the first line during drag');
pointer(rows[1],'pointermove');
check(countSelection() === '2 addresses', 'grow the address count and deduplicate the entry point');
press('Escape');
pointer(rows[1],'pointermove');
check(selection.isCollapsed && !countSelection(), 'escape cancels a whole-line drag');
drag(listing[1],listing[2]);
check(countSelection() === '2 addresses', 'assembly operands share the instruction address');
check(selection.toString().startsWith('0x1001f40') && selection.toString().includes('MOV RBP,RSP') &&
    !selection.toString().includes('4889e5'), 'copy visible assembly without hidden bytes');
selection.removeAllRanges();
check(!countSelection(), 'clear the count for a collapsed selection');
const link = one('#assembly a');
drag(link,link);
check(!link.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,altKey:true})) &&
    !location.hash && selection.toString().includes('used by'), 'select a link without following it');
selection.removeAllRanges();
check(rows.map(row => row.textContent).join('\n') === original, 'preserve source text');

const loop = rows[1].querySelector('.fold');
loop.click();
drag(rows[0],rows[6]);
const visibleCode = [rows[0],rows[1],rows[6]].map(row => row.textContent).join('\n');
check(selection.toString() === visibleCode && countSelection() === '3 addresses',
    'count only the distinct addresses on visible lines across a folded loop');
loop.click();
check(selection.toString() === rows.slice(0,7).map(row => row.textContent).join('\n') &&
    el('selection-size').textContent === '4 addresses', 'unfolding refreshes a live selection');
loop.click();
check(el('selection-size').textContent === '3 addresses' &&
    source.dispatchEvent(new KeyboardEvent('keydown',{key:'c',ctrlKey:true,bubbles:true,cancelable:true})) &&
    source.dispatchEvent(new ClipboardEvent('copy',{bubbles:true,cancelable:true})) &&
    selection.toString() === visibleCode, 'leave Ctrl+C to the browser on the visible selection');
click('#copy-code');
check(el('copy-format').value === 'text' && el('copy-output').value === visibleCode,
    'the copy dialog offers the same visible pseudocode as the native selection');
click('#copy-close');
selection.removeAllRanges();
loop.click();

function wheel(opts) {
    return asm.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:33,...opts}));
}
asm.style.width = '200px';
asm.scrollLeft = asm.scrollTop = 0;
check(wheel({}) && wheel({altKey:true,ctrlKey:true}) && wheel({altKey:true,deltaX:3}),
    'keep native scrolling, zoom and trackpad gestures');
check(!wheel({altKey:true}) && asm.scrollLeft === 33 && !asm.scrollTop, 'pan with Alt + wheel');
check(!wheel({altKey:true,deltaY:-1,deltaMode:2}) && !asm.scrollLeft,
    'support page-sized wheel events and clamp at the start');

const long = Array.from({length:10003},(_,i) => 'code ' + i).join('\n');
const p = pane('source',{text:long,spans:[]},'');
render(p,10000);
const later = one('#source .row');
check(later.dataset.line === '10001' && numbered(later) &&
    later.parentNode.style.getPropertyValue('--line-digits') === '5ch',
    'reserve enough digits and continue numbering on later pages');
"""
