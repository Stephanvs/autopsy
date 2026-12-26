"""Verify keyboard navigation and minimum scrolling in a standalone report."""

CHECKS = r"""
const code = one('#source .code'), asm = one('#assembly .code'), selection = window.getSelection();
const at = n => one('#source .row[data-line="' + n + '"]');
const position = () => Number(one('#source .active')?.dataset.line);
const character = () => Array.from(CSS.highlights.get('code-cursor') ?? [])[0];
function key(key,options={},target=document.activeElement) {
    return !target.dispatchEvent(new KeyboardEvent('keydown',{key,...options,bubbles:true,cancelable:true}));
}
function within(target,box=code) {
    const r = target.getBoundingClientRect(), b = box.getBoundingClientRect();
    return r.left >= b.left && r.right <= b.left+box.clientWidth && r.top >= b.top && r.bottom <= b.top+box.clientHeight;
}
const original = entries[0].source.Recovered.text.text;
const ctrl = {ctrlKey:true};
const alt = {altKey:true};
press('2',true);
check(document.activeElement === code && key('ArrowDown') && position() === 1,
    'start at the first visible line of the focused pane');
{
    const blink = row => row.getAnimations().find(a => a.animationName === 'code-blink');
    const system = matches => prefersReducedMotion.dispatchEvent(new MediaQueryListEvent('change',{matches}));
    system(false);
    check(!blink(at(1)), 'default to a steady cursor');
    click('#settings');
    el('settings-blink').value = '1200';
    click('#settings-apply');
    code.focus();
    key('Home',ctrl);
    const row = at(1), glyph = character(), token = row.querySelector('.Type'), animation = blink(row);
    const text = code.textContent;
    const fill = () => getComputedStyle(row,'::highlight(code-cursor)').backgroundColor;
    check(animation?.effect.getTiming().duration === 1200, 'use the selected duration for one full blink');
    animation.pause();
    animation.currentTime = 1;
    const visible = fill();
    animation.currentTime = 900;
    check(visible !== 'rgba(0, 0, 0, 0)' && fill() === 'rgba(0, 0, 0, 0)' &&
        getComputedStyle(token,'::highlight(code-cursor)').color === getComputedStyle(token).color,
        'the hidden phase reveals the underlying syntax color');
    check(at(1) === row && character() === glyph && selection.isCollapsed && code.textContent === text,
        'blinking keeps the printed text, row, cursor range and selection intact');
    key('ArrowRight');
    check(fill() === visible && animation.currentTime === 0, 'restart visibly on keyboard movement');
    asm.focus();
    check(!blink(row), 'stop blinking when focus leaves the code pane');
    key('Home',ctrl);
    const instruction = one('#assembly .active');
    check(blink(instruction) && all('.cursor-glyph').length === 1, 'move the blink to assembly');
    system(true);
    check(!blink(instruction) && character(), 'stop a live animation when the device requests reduced motion');
    system(false);
    check(blink(instruction), 'resume the selected interval when the device permits it');
    press('Escape');
    check(!blink(instruction) && !character() && !one('.cursor-glyph'), 'clear the animation with the cursor');
    click('#settings');
    click('#settings-reset-motion');
    click('#settings-apply');
    system(prefersReducedMotion.matches);
    code.focus();
    key('Home',ctrl);
}
const top = code.scrollTop;
key('ArrowDown');
check(position() === 2 && document.activeElement === code && code.scrollTop === top &&
    all('#assembly .active').some(row => row.textContent.includes('CMP')), 'sync a visible line without moving the view');
key('End');
check(character().toString() === '{' && within(character()), 'jump to the last character of a code line');
key('Home');
check(character().toString() === at(2).textContent[0] && el('status').textContent.startsWith('Line 2 · Column 1'),
    'return to the start of the actual text without counting the fold control or gutter');
at(2).querySelector('.fold').click();
key('ArrowDown');
check(position() === 7 && at(3).hidden, 'skip a closed loop going down');
key('ArrowUp');
check(position() === 2 && at(3).hidden, 'return to the folded opener going up');
key('End',ctrl);
check(position() === 8 && at(3).hidden && within(character()), 'jump to the last line without changing the fold');
key('Home',ctrl);
check(position() === 1 && within(character()) && !key('ArrowDown',{shiftKey:true}) &&
    !key('ArrowLeft',ctrl), 'leave modified selection and word keys to the browser');
check(key('a',ctrl) && code.contains(selection.anchorNode) && code.contains(selection.focusNode) &&
    selection.toString().includes('while') && !selection.toString().includes('a % b'),
    'select all displayed source text without the other pane or hidden lines');
const chosen = selection.toString();
check(!key('ArrowDown') && !key('c',ctrl) && selection.toString() === chosen && document.activeElement === code,
    'preserve an existing text selection and its native shortcuts');
selection.removeAllRanges();
at(2).querySelector('.fold').click();
check(key('a',{metaKey:true}) && selection.toString().trimEnd() === original.trimEnd(),
    'Cmd+A selects the fully expanded source');
selection.removeAllRanges();
press('Escape');
check(!character() && !one('.active'), 'clearing a selection also clears the keyboard cursor');
press('3',true);
key('Home',ctrl);
key('ArrowDown');
check(document.activeElement === asm && one('#assembly .active').dataset.line === '2', 'move in the assembly pane');
const address = reportHistory.currentAddress(), instruction = one('#assembly .active');
check(key('ArrowDown',alt) && key('PageUp',alt) && key('5',alt) &&
    reportHistory.currentAddress() === address && one('#assembly .active') === instruction,
    'panning assembly keeps the selected instruction and address');
key('a',ctrl);
check(selection.toString().includes('MOV RBP,RSP') && !selection.toString().includes('4889e5') &&
    !selection.toString().includes('a % b'), 'assembly page selection respects hidden bytes');
selection.removeAllRanges();
const link = one('#assembly a');
link.focus();
check(!key('ArrowDown') && document.activeElement === link && !key('a',ctrl,el('query')),
    'do not intercept links or the filter box');
click('#sync');
panes[0] = pane('source',{text:'x🦀e\u0301z\na\nabcde\n\n'+ 'b'.repeat(260),spans:[]},'');
code.focus();
key('Home',ctrl);
key('ArrowRight');
check(character().toString() === '🦀' && selection.isCollapsed, 'move one Unicode character at a time');
key('ArrowRight');
check(character().toString() === 'e\u0301', 'keep a combining mark with its base');
key('ArrowDown');
check(position() === 2 && character().toString() === 'a', 'clamp to a shorter line');
key('ArrowDown');
check(position() === 3 && character().toString() === 'c', 'restore the intended column on a longer line');
key('ArrowLeft');
check(character().toString() === 'b', 'step left');
key('ArrowDown');
check(position() === 4 && !character(), 'allow an empty line');
key('End',ctrl);
check(position() === 5 && code.scrollLeft > 0 && within(character()), 'scroll just enough to expose a distant character');
const left = code.scrollLeft, y = code.scrollTop;
key('ArrowLeft');
check(code.scrollLeft === left && code.scrollTop === y, 'leave a fully visible character in place');
key('Home');
check(code.scrollLeft < left && within(character()), 'expose the first column without moving the entire document');

const long = Array.from({length:810},(_,n) => 'row ' + (n+1)).join('\n');
panes[0] = pane('source',{text:long,spans:[]},'');
key('Home',ctrl);
key('PageDown');
const page = position();
check(page > 1 && page < 400 && within(character()), 'advance by the visible pane height');
key('PageUp');
check(position() === 1, 'reverse a screen step');
code.scrollTop = 216;
const start = code.scrollTop;
key('ArrowDown',ctrl);
const bottom = position();
check(bottom > page && within(character()) && code.scrollTop === start, 'jump to the lower visible edge');
key('ArrowUp',ctrl);
check(position() > 1 && position() < bottom && within(character()) && code.scrollTop === start,
    'jump to the upper visible edge without scrolling');

at(90).click();
key('Home');
key('ArrowRight');
const cursor = character(), detail = el('status').textContent;
const height = at(90).getBoundingClientRect().height;
const offset = n => at(n).getBoundingClientRect().top-code.getBoundingClientRect().top;
const centered = () => Math.abs(offset(90)+(height-code.clientHeight)/2) <= 1;
function currentVisit() {
    press('v',true);
    const visit = one('#history-list [aria-current=location]').dataset.visit;
    click('#history-close');
    return visit;
}
const visit = currentVisit();
check(key('5',alt) && centered(), 'center the cursor vertically');
const center = code.scrollTop;
check(key('ArrowDown',alt) && Math.abs(code.scrollTop-center-height) <= 1 &&
    key('ArrowUp',alt) && code.scrollTop === center, 'pan one line at a time in either direction');
check(key('PageDown',alt) && code.scrollTop > center+height && key('PageUp',alt) && code.scrollTop === center,
    'pan a screen at a time without advancing the cursor');
selection.setBaseAndExtent(at(89),0,at(90),at(90).childNodes.length);
const selected = selection.toString();
check(key('PageDown',alt) && selected && selection.toString() === selected,
    'pan without dropping a native text selection');
selection.removeAllRanges();
click('#commands');
all('#commands-list button').find(node => node.textContent.startsWith('Center code on cursor')).click();
check(centered() && document.activeElement === code && character() === cursor && position() === 90 &&
    el('status').textContent === detail && currentVisit() === visit,
    'center from Commands without replacing the cursor or appending history');
el('query').focus();
check(!key('5',alt) && !key('PageDown',alt) && code.scrollTop === center, 'keep pan shortcuts inside code');
code.focus();

const margin = el('settings-scroll-margin');
function marginSettings() {
    click('#settings');
    el('settings-query').value = 'scroll margin';
    el('settings-query').dispatchEvent(new Event('input'));
}
marginSettings();
check(margin.value === '0' && margin.offsetWidth && one('#settings-dialog .content').scrollWidth <=
    el('settings-dialog').clientWidth, 'find the zero-line default in a narrow settings dialog');
margin.value = '2';
click('#settings-cancel');
marginSettings();
check(margin.value === '0', 'cancel leaves the scroll margin unchanged');
margin.value = '2';
click('#settings-apply');
// The narrow split pane can fit just four lines. Give the requested
// two lines on either side of the cursor room before testing the clamp.
click('[data-layout=source]');
code.focus();
code.scrollTop += offset(90)-height;
key('ArrowUp');
check(position() === 89 && Math.abs(offset(89)-2*height) <= 1 && within(character()),
    'move the view before the cursor reaches the top');
code.scrollTop += offset(89)+2*height-code.clientHeight;
key('ArrowDown');
check(position() === 90 && Math.abs(code.clientHeight-offset(90)-3*height) <= 1 && within(character()),
    'keep two lines below a descending cursor');
const anchored = code.scrollTop;
key('ArrowDown',ctrl);
check(code.scrollTop === anchored && position() > 90, 'explicit window-edge navigation still preserves the view');
click('[data-layout=both]');
marginSettings();
check(margin.value === '2', 'show the applied value when reopened');
margin.value = '12';
click('#settings-apply');
code.style.maxHeight = '120px';
code.focus();
key('ArrowDown');
const room = Math.floor((code.clientHeight/height-1)/2);
check(room < 12 && within(character()) && offset(position()) >= room*height-1 &&
    code.clientHeight-offset(position()) >= (room+1)*height-1, 'reduce a large margin to fit a short pane');
code.style.maxHeight = '';
marginSettings();
click('#settings-reset-scroll');
check(margin.value === '0', 'reset scrolling independently');
click('#settings-apply');
code.focus();
code.scrollTop += offset(position())-height;
const resetTop = code.scrollTop;
key('ArrowUp');
check(code.scrollTop === resetTop && within(character()), 'zero margin scrolls only past the edge');
at(400).click();
key('ArrowDown');
check(position() === 401 && panes[0].start === 400 && document.activeElement === code && within(character()),
    'cross a rendered page boundary and retain keyboard focus');
key('a',ctrl);
check(selection.toString().startsWith('row 401') && selection.toString().trimEnd().endsWith('row 800'),
    'select exactly the rendered page');
selection.removeAllRanges();
key('ArrowUp');
check(position() === 400 && panes[0].start === 0 && within(character()), 'return to the previous rendered page');
key('End',ctrl);
check(position() === 810 && within(character()), 'reach the last row of the final partial page');
key('ArrowDown');
check(position() === 810 && document.activeElement === code, 'clamp at the listing end');
const folded = ['if (ok) {',...Array(401).fill('  work();'),'}','next();'].join('\n');
panes[0] = pane('source',{text:folded,spans:[]},'');
key('Home',ctrl);
at(1).querySelector('.fold').click();
key('ArrowDown');
check(position() === 404 && at(401).hidden && at(403).hidden && within(character()),
    'skip a closed span across a page boundary');
key('ArrowUp');
check(position() === 1 && at(2).hidden && document.activeElement === code,
    'return to the closed opener without expanding the intervening page');
render(panes[0],401);
check(!at(402).hidden && !panes[0].folds.get(0).closed, 'an explicit jump into the folded code reveals it');
panes[0] = pane('source',undefined,'Unavailable');
check(!key('ArrowDown') && !key('a',ctrl), 'leave empty pane shortcuts alone');
"""
