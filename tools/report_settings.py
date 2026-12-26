"""Settings checks for the standalone HTML browser, run by check_report.py."""

CHECKS = r"""
const source = one('#source .code'), asm = one('#assembly .code');
const dialog = el('settings-dialog'), field = el('settings-query');
const size = node => parseFloat(getComputedStyle(node).fontSize);
const keyword = one('#assembly .Keyword');
const defaultSize = size(source), defaultResultSize = size(one('.item')), before = source.textContent;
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
const named = kind => all('#source .' + kind);
check(named('Parameter').length > 2 && named('Parameter').every(n => ['a','b'].includes(n.textContent)) &&
    named('Variable').length === 2 && named('Variable').every(n => n.textContent === 'next') &&
    named('Global')[0].textContent === 'gcd', 'separate parameter uses, locals and symbols');
for (const kind of ['Parameter','Variable','Global']) {
    const initial = getComputedStyle(named(kind)[0]).color;
    setting('color-' + kind,'#76156d','input');
    check(named(kind).every(n => getComputedStyle(n).color === 'rgb(118, 21, 109)'), 'preview ' + kind + ' color');
    click('#settings-reset-' + kind);
    check(getComputedStyle(named(kind)[0]).color === initial, 'restore ' + kind + ' color');
}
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
const picker = el('settings-file'), fileStatus = el('settings-file-status');
let name, blob, picks = 0;
URL.createObjectURL = file => { blob = file; return 'blob:null/test'; };
URL.revokeObjectURL = () => {};
HTMLAnchorElement.prototype.click = function() { name = this.download; };
picker.click = () => picks++;
function load(file) {
    Object.defineProperty(picker,'files',{configurable:true,value:[file]});
    return picker.onchange();
}
// Chromium can exhaust its virtual time while waiting for many separate file reads.
const importText = text => {
    const bytes = typeof text === 'string' ? new TextEncoder().encode(text) : text;
    return load({size:bytes.length,arrayBuffer:async () => bytes.buffer});
};
click('#settings');
setting('query','json','input');
check(el('settings-import').offsetWidth && el('settings-export').offsetWidth && !name && !picks,
      'find theme files without a download or picker');
setting('query','','input');
click('#settings-import');
check(picks === 1, 'open the file picker on request');
setting('theme','light');
setting('color-Keyword','#334455','input');
setting('theme','dark');
setting('color-Keyword','#89abcd','input');
setting('source-font','Menlo');
setting('source-size','20');
setting('source-spacing','16');
setting('functions-size','17');
click('#settings-export');
check(name === 'gutted-theme.json' && blob.type.startsWith('application/json'), 'download theme JSON');
const saved = await blob.text();
check(saved.includes('\n  "version": 1') && JSON.stringify(JSON.parse(saved)) === JSON.stringify({
    version:1, mode:'dark', light:{Keyword:'#334455'}, dark:{Keyword:'#89abcd'},
    views:{source:{font:'Menlo',size:20,spacing:16},functions:{size:17}}
}), 'readable export contains only appearance settings');
click('#settings-reset-theme');
click('#settings-reset-type');
await load(new File([saved],'theme.json'));
check(theme() === 'dark' && getComputedStyle(keyword).color === 'rgb(137, 171, 205)' &&
    size(source) === 20 && size(one('.item')) === 17 && getComputedStyle(source).lineHeight === '36px' &&
    getComputedStyle(source).fontFamily.includes('Menlo'), 'file round trip for palette and text');
setting('theme','light');
check(getComputedStyle(keyword).color === 'rgb(51, 68, 85)', 'retain the inactive palette');
click('#settings-apply');
click('#settings');
await importText('{"version":1,"dark":{"Number":"#234567"}}');
check(el('settings-theme').value === 'system' && size(source) === defaultSize && size(one('.item')) === defaultResultSize,
    'sparse files start from built-in defaults');
setting('theme','dark');
check(el('settings-color-Number').value === '#234567' && getComputedStyle(keyword).color === dark,
    'apply just the selected overrides');
click('#settings-cancel');
check(theme() === 'light' && size(source) === 20 && getComputedStyle(keyword).color === 'rgb(51, 68, 85)',
    'cancel a file preview');
click('#settings');
for (const [invalid,reason] of [
    ['{','UTF-8'], [new Uint8Array([0xff]),'UTF-8'], ['{"version":2}','version'],
    ['{"version":1,"mode":"sepia"}','mode'], ['{"version":1,"dark":null}','object'],
    ['{"version":1,"light":{"__proto__":"#ffffff"}}','Unknown'],
    ['{"version":1,"mode":"dark","light":{"Keyword":"url(file)"}}','#RRGGBB'],
    ['{"version":1,"dark":{"Type":"$Type"}}','Circular'],
    ['{"version":1,"light":{"Type":"$Keyword","Number":"$Type","Keyword":"$Number"}}','Circular'],
    ['{"version":1,"mode":"dark","light":{"Address":"$constructor"}}','Unknown'],
    ['{"version":1,"light":{"Keyword":"$dark.Type"}}','Unknown'],
    ['{"version":1,"views":{"other":{}}}','Unknown'],
    ['{"version":1,"views":{"source":{"font":"unlisted"}}}','font'],
    ['{"version":1,"views":{"source":{"size":"22"}}}','size'],
    ['{"version":1,"mode":"dark","views":{"source":{"size":22},"assembly":{"spacing":5}}}','spacing'],
    ['{"version":1}'.padEnd(16385),'16 KiB']
]) {
    await importText(invalid);
    check(fileStatus.textContent.includes(reason) && theme() === 'light' && size(source) === 20 &&
        getComputedStyle(keyword).color === 'rgb(51, 68, 85)', 'reject the whole theme on invalid ' + reason);
}
let complete;
const pending = load({size:10,arrayBuffer:() => new Promise(resolve => { complete = resolve; })});
click('#settings-cancel');
click('#settings');
complete(new TextEncoder().encode('{"version":1,"mode":"dark"}').buffer);
await pending;
check(theme() === 'light' && size(source) === 20, 'ignore late file reads after reopening settings');
await importText('{"version":1}'.padEnd(16384));
check(theme() === system && size(source) === defaultSize, 'allow a valid file at the byte limit after errors');
const linked = {version:1,mode:'light',light:{Keyword:'$Type',Type:'$Number',Number:'#445566'},dark:{Keyword:'$Text'}};
await importText(JSON.stringify(linked));
const swatch = id => el('settings-color-' + id);
check(getComputedStyle(keyword).color === 'rgb(68, 85, 102)' && swatch('Keyword').title.includes('$Type') &&
    swatch('Type').value === '#445566', 'resolve forward references and display the direct link');
setting('theme','dark');
check(swatch('Keyword').value === swatch('Text').value && swatch('Keyword').title.includes('$Text'),
    'resolve against the active built-in palette');
setting('theme','light');
click('#settings-export');
const linksFile = await blob.text();
check(JSON.stringify(JSON.parse(linksFile)) === JSON.stringify(linked), 'export links without flattening either palette');
click('#settings-reset-theme');
await importText(linksFile);
setting('color-Number','#010203','input');
check(getComputedStyle(keyword).color === 'rgb(1, 2, 3)' && swatch('Type').value === '#010203',
    'updates propagate through imported links');
click('#settings-reset-Number');
check(swatch('Keyword').value === swatch('Number').value && swatch('Keyword').value !== '#010203',
    'reset the target to its default and keep dependents linked');
click('#settings-apply');
click('#settings');
setting('color-Type','#aabbcc','input');
setting('color-Number','#223344','input');
check(swatch('Keyword').value === '#aabbcc' && !swatch('Type').title, 'editing an alias unlinks just that value');
click('#settings-reset-Keyword');
check(getComputedStyle(keyword).color === light && !swatch('Keyword').title, 'reset a link to the original token color');
click('#settings-cancel');
click('#settings');
setting('color-Number','#112233','input');
check(swatch('Keyword').value === '#112233' && swatch('Type').title.includes('$Number'),
    'cancel restores the applied links');
click('#settings-reset-theme');
setting('theme','light');
check(getComputedStyle(keyword).color === light && !swatch('Keyword').title, 'reset the entire linked palette');
click('#settings-apply');
check(source.textContent === before && el('name').textContent === 'gcd', 'settings preserve the code and location');
"""
