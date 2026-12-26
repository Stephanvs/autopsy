"""Check print ranges and paged output without invoking an operating system printer."""

CHECKS = r"""
const dialog = el('print-dialog'), scope = el('print-scope'), view = el('print-pane');
const preview = el('print-preview'), output = el('print-output'), submit = el('print-submit');
const source = one('#source .code'), asm = one('#assembly .code'), selection = window.getSelection();
const code = () => preview.querySelector('pre')?.textContent;
const original = entries[0].source.Recovered.text.text, jobs = [];
let blocked = false;
window.print = () => {
    if (blocked) throw Error('Unavailable');
    // Apply just the print rules to the disposable copy while measuring it.
    const sheet = document.createElement('style');
    sheet.textContent = Array.from(document.styleSheets).flatMap(style => Array.from(style.cssRules))
        .filter(rule => rule.media?.mediaText === 'print').flatMap(rule => Array.from(rule.cssRules))
        .map(rule => rule.cssText).join('\n');
    document.head.append(sheet);
    jobs.push({
        code:output.querySelector('pre')?.textContent, rule:el('print-page').textContent,
        listingOnly:output.offsetHeight > 0 && !dialog.offsetHeight && !one('main').offsetHeight &&
            !one('header').offsetHeight && !one('footer').offsetHeight,
        inert:!output.querySelector('button,a,input,img,script,style,[href],[data-at]'),
        black:Array.from(output.querySelectorAll('*')).every(node => getComputedStyle(node).color === 'rgb(0, 0, 0)')
    });
    sheet.remove();
    window.dispatchEvent(new Event('afterprint'));
};
function shortcut(node,extra={}) {
    return node.dispatchEvent(new KeyboardEvent('keydown',{key:'p',ctrlKey:true,bubbles:true,cancelable:true,...extra}));
}
function set(field,value) {
    field.value = value;
    field.dispatchEvent(new Event('change',{bubbles:true}));
}
function fits() {
    return dialog.scrollWidth <= dialog.clientWidth && preview.scrollWidth <= preview.clientWidth &&
        submit.getBoundingClientRect().bottom <= innerHeight;
}
check(!dialog.open && !output.childNodes.length && !jobs.length, 'nothing prints on load');
check(shortcut(el('query')) && shortcut(source,{shiftKey:true}) && shortcut(asm,{altKey:true}) &&
    !dialog.open, 'leave system and text-input shortcuts alone');
source.focus();
check(!shortcut(source) && dialog.open && document.activeElement === view && fits(),
    'Ctrl+P inside a code pane opens options and keeps the preview on screen');
check(view.value === 'source' && scope.value === 'all' && code() === original &&
    preview.querySelector('strong').textContent.includes('gcd') && el('print-bytes').disabled,
    'preview original pseudocode without gutter decorations');
click('#print-heading');
check(!preview.querySelector('strong') && code() === original && !jobs.length, 'heading is optional');
set(scope,'selected');
check(submit.disabled && !code(), 'no fallback to all when a selection is missing');
click('#print-cancel');
check(!jobs.length && !dialog.open && !preview.childNodes.length && document.activeElement === source,
    'cancel leaves code focused and sends nothing');

const rows = all('#assembly .row');
selection.setBaseAndExtent(rows[1],0,rows[2],rows[2].childNodes.length);
const selected = selection.toString();
press('p',true);
el('commands-query').value = 'Print listing';
el('commands-query').dispatchEvent(new Event('input'));
click('#commands-list button');
check(dialog.open && view.value === 'assembly' && scope.value === 'selected' && code() === selected &&
    !code().includes('4889e5') && fits(), 'preserve selected assembly through the command picker');
click('#print-bytes');
check(code().includes('4889e5') && !el('bytes').checked && asm.classList.contains('compact'),
    'include instruction bytes independently of the live pane');
set(view,'source');
check(submit.disabled && !code(), 'never reuse a selection from the other pane');
set(view,'assembly');
set(scope,'all');
check(code().startsWith('gcd:') && code().includes('used by'), 'include assembly label rows');
click('#print-labels');
check(!code().includes('gcd:') && !code().includes('used by') && code().includes('JMP place_1001f4a'),
    'omit labels while preserving operands');
set(el('print-paper'),'A4');
set(el('print-margin'),'20mm');
click('#print-black');
check(!jobs.length && !output.childNodes.length, 'page setup never starts printing');
const expected = code();
submit.click();
check(jobs.length === 1 && jobs[0].listingOnly && jobs[0].inert && jobs[0].black && jobs[0].code === expected &&
    jobs[0].rule.includes('size: A4') && jobs[0].rule.includes('margin: 20mm'),
    'only an explicit request prints inert code and headings with the chosen page options');
check(!output.childNodes.length && !el('print-page').textContent && !body.classList.contains('printing'),
    'restore ordinary report styles after printing');
blocked = true;
submit.click();
check(!output.childNodes.length && !body.classList.contains('printing') && dialog.open &&
    el('print-status').textContent.includes('could not'), 'a blocked print dialog leaves a usable preview');
click('#print-cancel');
check(selection.toString() === selected && !el('bytes').checked && !location.hash,
    'preserve the original selection, byte visibility and position');
selection.removeAllRanges();

click('#source [data-line="2"] .fold');
source.focus();
shortcut(source);
check(code() === original, 'whole function includes the body of closed folds');
set(scope,'page');
check(!code().includes('a % b;') && code().includes('while') && !code().includes('…'),
    'the rendered page skips hidden lines and fold controls');
dialog.dispatchEvent(new Event('cancel',{cancelable:true}));
const lines = Array.from({length:460},(_,i) => 'row ' + (i+1));
lines[402] = '<img src=x onerror=window.bad=true> & "test"';
panes[0] = pane('source',{text:lines.join('\n'),spans:[]},'');
render(panes[0],400);
source.focus();
source.scrollTop = 90;
const top = source.scrollTop, rect = source.getBoundingClientRect();
const visibleRows = all('#source .row').filter(row => {
    const r = row.getBoundingClientRect();
    return r.bottom > rect.top && r.top < rect.top+source.clientHeight;
});
shortcut(source);
check(code() === lines.join('\n') && !preview.querySelector('img') && !window.bad, 'keep all pages as inert text');
set(scope,'page');
check(code() === lines.slice(400).join('\n') && el('print-status').textContent.includes('401–460 of 460'),
    'page reports the exact bounds of the later window');
set(scope,'visible');
check(code() === visibleRows.map(row => row.textContent).join('\n') && visibleRows.length < 60,
    'visible range includes partially visible lines and excludes offscreen rows');
click('#print-cancel');
check(source.scrollTop === top && panes[0].start === 400 && jobs.length === 1, 'cancel leaves the reader in place');
"""
