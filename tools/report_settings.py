"""Settings checks for the standalone HTML browser, run by check_report.py."""

CHECKS = r"""
const source = one('#source .code'), asm = one('#assembly .code');
const dialog = el('settings-dialog'), field = el('settings-query');
const size = node => parseFloat(getComputedStyle(node).fontSize);
const keyword = one('#assembly .Keyword');
const defaultSize = size(source), before = source.textContent;
const system = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
const theme = () => document.documentElement.dataset.theme;
function setting(name, value, event='change') {
    const node = el('settings-' + name);
    node.value = value;
    node.dispatchEvent(new Event(event,{bubbles:true}));
}
check(theme() === system && !dialog.open, 'follow the system at startup');
click('#settings');
check(dialog.open && document.activeElement === field, 'focus settings search');
check(one('#settings-dialog .content').scrollWidth <= dialog.clientWidth, 'settings fit the dialog');
setting('theme','light');
const light = getComputedStyle(keyword).color;
setting('theme','dark');
const dark = getComputedStyle(keyword).color;
check(theme() === 'dark' && getComputedStyle(body).color !== 'rgb(29, 43, 48)' &&
    light !== dark, 'dark background, text and syntax');
setting('color-Keyword','#89abcd','input');
check(getComputedStyle(keyword).color === 'rgb(137, 171, 205)', 'preview syntax color');
setting('theme','light');
check(getComputedStyle(keyword).color === light, 'color override is per palette');
setting('theme','dark');
check(getComputedStyle(keyword).color === 'rgb(137, 171, 205)', 'restore dark override');
click('#settings-reset-Keyword');
check(getComputedStyle(keyword).color === dark, 'reset a single color');
setting('query','assembly FONT','input');
check(one('.setting-theme').hidden && !one('.setting-type').hidden &&
    el('settings-assembly-font').offsetWidth && !el('settings-source-font').offsetWidth, 'filter by view and option');
setting('query','no such preference','input');
check(all('#settings-dialog .setting-heading').every(h => !h.offsetWidth) &&
    dialog.innerText.includes('No matching settings'), 'explain empty settings');
setting('query','','input');
setting('source-size','20');
setting('source-font','Menlo');
setting('source-spacing','16');
setting('functions-size','17');
check(size(source) === 20 && size(asm) === defaultSize && size(one('.item')) === 17, 'independent view sizes');
check(getComputedStyle(source).fontFamily.includes('Menlo') && getComputedStyle(source).lineHeight === '36px',
    'font and line spacing preview');
click('#settings-cancel');
check(!dialog.open && theme() === system && size(source) === defaultSize, 'cancel restores every view');
click('#settings');
setting('theme','dark');
setting('assembly-size','18');
click('#settings-apply');
check(theme() === 'dark' && size(asm) === 18, 'apply settings to this tab');
asm.focus();
press('=',true);
check(size(asm) === 19 && size(source) === defaultSize, 'zoom focused view only');
press('-',true);
check(size(asm) === 18, 'zoom out');
press('0',true);
check(size(asm) === defaultSize, 'reset zoom');
click('#settings');
setting('assembly-size','22');
click('#settings-reset-type');
check(size(asm) === defaultSize && theme() === 'dark', 'reset one group');
setting('theme','light');
dialog.dispatchEvent(new Event('cancel',{cancelable:true}));
check(!dialog.open && theme() === 'dark', 'dismiss restores the last applied theme');
click('#settings');
click('#settings-reset-theme');
click('#settings-apply');
check(theme() === system && el('settings-theme').value === 'system', 'reset theme to system');
check(source.textContent === before && el('name').textContent === 'gcd', 'settings preserve the code and location');
"""
