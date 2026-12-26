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

const root = document.documentElement;
const overlay = el('settings-overlay');
const fontOf = node => getComputedStyle(node).fontFamily;
const item = () => one('#functions .item');
check(!root.hasAttribute('data-cursor-focused') && !root.hasAttribute('data-cursor-unfocused'),
      'default cursor appearance is untouched');
click('#settings');
setting('query','unfocused cursor','input');
check(swatch('CursorUnfocused').offsetWidth && !swatch('CursorFocused').offsetWidth, 'find a cursor setting');
setting('query','','input');
setting('color-CursorFocused','#001122','input');
setting('color-CursorUnfocused','#ffeedd','input');
const samples = all('#settings-dialog .cursor-sample');
check(getComputedStyle(samples[0]).color === 'rgb(255, 255, 255)' &&
      getComputedStyle(samples[1]).color === 'rgb(0, 0, 0)', 'choose a legible foreground for each cursor');
setting('theme','dark');
check(!root.hasAttribute('data-cursor-focused') && !root.hasAttribute('data-cursor-unfocused'),
      'cursor overrides are independent between palettes');
setting('theme','light');
setting('source-font','Cascadia Mono');
setting('assembly-font','$source.font');
setting('functions-font','Menlo');
setting('functions-size','16');
setting('imports-font','Courier New');
setting('imports-spacing','4');
check(fontOf(asm).includes('Cascadia Mono') && fontOf(source).includes('Cascadia Mono') &&
      fontOf(item()).includes('Menlo'), 'link one property without affecting unrelated views');
setting('source-font','$assembly.font');
check(el('settings-type-status').textContent.includes('Circular') && fontOf(asm).includes('Cascadia Mono') &&
      el('settings-source-font').value === 'Cascadia Mono', 'reject a circular link in the dialog');
setting('source-font','JetBrains Mono');
check(fontOf(asm).includes('JetBrains Mono') && !el('settings-type-status').textContent,
      'editing a target updates its followers and clears the error');
click('#settings-apply');
source.focus();
source.dispatchEvent(new KeyboardEvent('keydown',{key:'Home',bubbles:true}));
const cursorStyle = () => getComputedStyle(one('#source .row'),'::highlight(code-cursor)');
check(CSS.highlights.has('code-cursor') && cursorStyle().backgroundColor === 'rgb(0, 17, 34)' &&
      cursorStyle().color === 'rgb(255, 255, 255)', 'paint the focused code cursor');
asm.focus();
check(cursorStyle().backgroundColor === 'rgb(255, 238, 221)' && cursorStyle().color === 'rgb(0, 0, 0)',
      'switch to the inactive cursor when focus moves');
{
    const speed = el('settings-blink'), reduce = el('settings-reduce-motion'), hint = el('settings-motion-hint');
    const device = matches => prefersReducedMotion.dispatchEvent(new MediaQueryListEvent('change',{matches}));
    const reduced = () => root.hasAttribute('data-reduced-motion');
    check(reduced() === prefersReducedMotion.matches, 'follow the device motion preference from startup');
    device(false);
    click('#settings');
    setting('query','motion','input');
    check(speed.offsetWidth && reduce.offsetWidth && hint.offsetWidth && speed.value === '0' && !speed.disabled &&
        one('#settings-dialog .content').scrollWidth <= dialog.clientWidth, 'find motion controls at either width');
    setting('blink','800');
    reduce.click();
    check(speed.disabled && !reduced(), 'explain the motion override before applying it');
    click('#settings-cancel');
    click('#settings');
    check(!reduce.checked && speed.value === '0' && !speed.disabled, 'discard pending motion changes on cancel');
    setting('blink','2000');
    click('#settings-apply');
    source.focus();
    const animation = one('#source .row').getAnimations().find(a => a.animationName === 'code-blink');
    animation.pause();
    animation.currentTime = 100;
    check(cursorStyle().backgroundColor === 'rgb(0, 17, 34)', 'blink in the chosen cursor color');
    animation.currentTime = 1600;
    check(cursorStyle().backgroundColor === 'rgba(0, 0, 0, 0)', 'hide even a custom cursor between blinks');
    const probe = document.createElement('div');
    probe.style.cssText = 'scroll-behavior:smooth;transition:opacity 1s;animation:code-blink 1s infinite';
    body.append(probe);
    const style = getComputedStyle(probe);
    click('#settings');
    device(true);
    check(reduced() && speed.disabled && speed.value === '2000' && hint.textContent.includes('device') &&
        style.animationName === 'none' && style.transitionDuration === '0s' && style.scrollBehavior === 'auto',
        'a live device override switches off animations, transitions and smooth scrolling');
    device(false);
    check(!reduced() && !speed.disabled && style.animationName === 'code-blink' && style.scrollBehavior === 'smooth',
        'restore motion when the device allows it');
    reduce.click();
    click('#settings-apply');
    device(true);
    device(false);
    source.focus();
    check(reduced() && style.animationName === 'none' && cursorStyle().backgroundColor === 'rgb(0, 17, 34)',
        'an explicit reduction stays in force after device changes');
    click('#settings');
    check(reduce.checked && speed.disabled && speed.value === '2000', 'retain the chosen speed during reduction');
    click('#settings-reset-motion');
    click('#settings-apply');
    check(!reduced() && !root.hasAttribute('data-cursor-blink') && swatch('CursorFocused').value === '#001122',
        'reset motion independently of cursor colors');
    device(prefersReducedMotion.matches);
    probe.remove();
}
click('#strings');
check(fontOf(item()).includes('Menlo') && size(item()) === 16, 'string uses inherit results by default');
item().focus();
press('=',true);
check(size(item()) === 17, 'zoom the active list');
click('#imports');
check(fontOf(item()).includes('Courier New') && size(item()) === 16 && getComputedStyle(item()).paddingTop === '4px',
      'import list keeps independent font and spacing and inherits the base size');
click('#names');
check(size(item()) === 16 && fontOf(item()).includes('Menlo'), 'results stay unchanged after zooming strings');
click('#settings');
check(!overlay.checked, 'layering is opt-in');
overlay.checked = true;
await importText(JSON.stringify({version:1,light:{CursorUnfocused:'$Number',Number:'#ff9900'},
    views:{strings:{font:'$assembly.font'},imports:{size:'$strings.size',spacing:'$source.spacing'}}}));
check(theme() === 'light' && swatch('CursorFocused').value === '#001122' &&
      swatch('CursorUnfocused').value === '#ff9900' && fontOf(asm).includes('JetBrains Mono'),
      'layer sparse overrides on the current palette and view values');
check(one('#settings-dialog .content').scrollWidth <= one('#settings-dialog .content').clientWidth,
      'longer view choices and cursor previews fit the dialog');
click('#settings-export');
const layered = JSON.parse(await blob.text());
check(layered.light.CursorUnfocused === '$Number' && layered.views.strings.font === '$assembly.font' &&
      layered.views.strings.size === 17 && layered.views.imports.size === '$strings.size' &&
      layered.views.imports.font === 'Courier New' && layered.views.imports.spacing === '$source.spacing',
      'export a standalone merged theme without flattening the references');
for (const invalid of [{light:{Number:'$CursorUnfocused'}},{views:{source:{font:'$strings.font'}}},
    {views:{assembly:{size:'$source.font'}}},{views:{source:{font:'$missing.font'}}}]) {
    await importText(JSON.stringify({version:1,mode:'dark',...invalid}));
    check(fileStatus.textContent.includes('unchanged') && theme() === 'light' &&
          swatch('CursorUnfocused').value === '#ff9900', 'reject invalid or circular overlays atomically');
}
click('#settings-cancel');
click('#settings');
check(!overlay.checked && swatch('CursorUnfocused').value === '#ffeedd', 'cancel the layered preview');
await importText(JSON.stringify(layered));
setting('color-Number','#334455','input');
check(swatch('CursorUnfocused').value === '#334455', 'cursor reference survives standalone reimport');
click('#settings-apply');
click('#strings');
check(fontOf(item()).includes('JetBrains Mono') && size(item()) === 17, 'follow the font through an intermediate view');
click('#imports');
check(size(item()) === 17 && fontOf(item()).includes('Courier New'), 'follow a size without linking the font');
click('#settings');
click('#settings-reset-theme');
click('#settings-reset-type');
click('#settings-apply');
check(size(item()) === defaultResultSize && !root.hasAttribute('data-cursor-unfocused'),
      'group resets remove linked view values and restore the usual cursor');
"""

TOOLTIPS = r"""
const enabled = el('settings-tooltips'), dialog = el('settings-dialog'), field = el('settings-query');
const commands = el('commands'), sort = el('sort'), split = one('[data-layout=both]');
const data = [el('name'),one('.item'),one('#assembly [title]:not(button)'),el('settings-source-font')];
const titles = data.map(node => node.title);
const original = commands.title, storage = JSON.stringify(localStorage);
check(enabled.checked && original.includes('Alt+P') && commands.getAttribute('aria-label') === 'Commands' &&
    commands.getAttribute('aria-description') === original, 'preserve authored labels and describe shortcuts');
check(split.title.includes('pseudocode') && split.title.includes('assembly') &&
    el('names').title.includes('functions') && split.getAttribute('aria-description') === split.title,
    'supply action descriptions for buttons without titles');
click('#settings');
field.value = 'button hover';
field.dispatchEvent(new Event('input'));
check(enabled.offsetWidth && enabled.labels[0].textContent.includes('tooltips') &&
    !el('settings-theme').offsetWidth && el('settings-apply').title.includes('tab') &&
    one('#settings-dialog .content').scrollWidth <= dialog.clientWidth, 'find button tooltips and preview in the dialog');
enabled.click();
check(!commands.title && !split.title && !el('settings-apply').title &&
    commands.getAttribute('aria-label') === 'Commands' && commands.getAttribute('aria-description') === original,
    'suppress hover tips immediately without losing accessible names or descriptions');
check(data.every((node,i) => titles[i] && node.title === titles[i]), 'keep result, code, heading and form field titles');
click('#settings-cancel');
check(enabled.checked && commands.title === original && split.title && !dialog.open, 'cancel the tooltip preview');
click('#settings');
enabled.click();
click('#settings-apply');
click('#sort');
click('#sort-apply');
await Promise.resolve();
const latest = sort.getAttribute('aria-description');
check(!sort.title && latest.includes('Function') && sort.getAttribute('aria-label').includes('Function') &&
    !el('settings').title, 'applied preference suppresses live sort explanations while preserving the newest description');
const custom = document.createElement('button'), option = document.createElement('button');
custom.hidden = option.hidden = true;
custom.title = 'Open extra options';
custom.setAttribute('aria-label','Options');
custom.setAttribute('aria-description','Supplied by this control');
option.setAttribute('role','option');
option.title = 'Complete symbol data';
body.append(custom,option);
await Promise.resolve();
check(!custom.title && custom.getAttribute('aria-description') === 'Supplied by this control' &&
    custom.getAttribute('aria-label') === 'Options' && option.title === 'Complete symbol data',
    'keep authored accessibility text and ignore data options on late additions');
custom.title = 'Close extra options';
await Promise.resolve();
click('#settings');
check(!enabled.checked && !custom.title, 'keep the applied setting when reopening');
click('#settings-reset-tooltips');
check(enabled.checked && sort.title === latest && custom.title === 'Close extra options' &&
    commands.title === original, 'group reset shows current titles, including updates made while disabled');
dialog.dispatchEvent(new Event('cancel',{cancelable:true}));
check(!enabled.checked && !sort.title && !custom.title, 'Escape restores the last applied preference');
click('#settings');
enabled.click();
click('#settings-apply');
check(custom.title === 'Close extra options' && custom.getAttribute('aria-label') === 'Options' &&
    custom.getAttribute('aria-description') === 'Supplied by this control' && JSON.stringify(localStorage) === storage,
    'turn tooltips back on without writing preferences or replacing original metadata');
"""

TOOLTIP_PAGES = r"""
click('#settings');
click('#settings-tooltips');
click('#settings-apply');
click('#strings');
await Promise.resolve();
const arrows = () => all('#functions .paging button');
check(arrows().length === 2 && arrows().every(node => !node.title && node.getAttribute('aria-label').includes('results')),
    'newly created paging arrows keep accessible names while tooltips are off');
arrows()[1].click();
await Promise.resolve();
check(arrows()[0].getAttribute('aria-label') === 'Previous results' && !arrows()[0].title &&
    one('.item').title.includes('item 100'), 'recreated actions respect the setting and leave string data intact');
click('#settings');
click('#settings-reset-tooltips');
click('#settings-apply');
check(arrows().every(node => node.title === node.getAttribute('aria-label')), 'restore native hover titles on new controls');
"""

EXTRA_PROBES = {
    "settings-tooltips": ("functions", TOOLTIPS),
    "settings-tooltips-narrow": ("functions", TOOLTIPS, "390,844"),
    "settings-tooltip-pages": ("paged", TOOLTIP_PAGES, "390,844"),
}
