"""Verify exact integer, IEEE 754, packed color and linked-code previews on an offline export."""

CHECKS = r"""
const tip = el('code-preview');
const pause = ms => new Promise(resolve => setTimeout(resolve,ms));
function pointer(node, type='pointerover',pointerType='mouse') {
    node.dispatchEvent(new PointerEvent(type,{bubbles:true,pointerType}));
}
function wheel(deltaY,shiftKey=false) {
    tip.dispatchEvent(new WheelEvent('wheel',{deltaY,shiftKey,cancelable:true}));
}
const fits = () => {
    const r = tip.getBoundingClientRect();
    return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight;
};
const lines = () => one('#code-preview pre').textContent.split('\n');
const values = () => all('#code-preview dd').map(node => node.textContent);
const widthValues = index => {
    const group = all('#code-preview .number-widths tbody')[index];
    return Array.from(group.querySelectorAll('tr:first-child > *, .bytes-text span'),node => node.textContent);
};
const fitsNumber = () => fits() && tip.scrollWidth <= tip.clientWidth;
const floats = () => all('#code-preview .float-bits span').map(node => node.textContent);
const floatLabels = () => all('#code-preview .float-bits b').map(node => node.textContent);
const floatFits = () => one('#code-preview .float-bits').getBoundingClientRect().bottom <= tip.getBoundingClientRect().bottom;
const original = one('#assembly .code').textContent;
const caller = all('#assembly a').find(node => node.textContent === '0x1002267');
const branch = all('#assembly a').find(node => node.textContent === 'place_1001f69');
const signed = all('#assembly .Number').find(node => node.textContent === '-0x4');
check(tip.hidden && caller && branch && signed, 'sample contains previewable references and signed numbers');
check(!one('#assembly .bytes[data-preview]'), 'instruction bytes are not integer constants');
pointer(caller);
check(tip.hidden, 'wait for a pointer dwell');
pointer(caller,'pointerout');
await pause(380);
check(tip.hidden, 'cancel the delay on pointer exit');
caller.focus();
check(!tip.hidden && caller.getAttribute('aria-describedby') === tip.id &&
    tip.textContent.includes('int main(') && tip.textContent.includes('0x1002267') &&
    lines()[0].includes('CALL gcd'), 'keyboard focus previews a caller at its instruction');
check(fits() && lines().length === 5 && !location.hash, 'default size inside viewport without jumping');
wheel(-1);
check(lines().length === 4, 'wheel shrinks the preview');
wheel(1,true);
check(lines().length === 8 && fits(), 'shift increases size by four');
press('Escape');
check(tip.hidden && !caller.hasAttribute('aria-describedby') && caller.title === 'Go to 0x1002267',
    'restore original tooltip on dismissal');
branch.focus();
check(!tip.hidden && lines()[0].startsWith('0x1001f69') && tip.textContent.includes('+ 0x29'),
      'preview the target of an internal branch rather than the function start');
signed.focus();
check(values().join() === '-4,-0x4,-0o4,-0b100', 'negative integer uses sign and magnitude');
check(widthValues(0).join() === '1,-4,252,0xfc,BE ·,LE ·' &&
    widthValues(3).slice(0,4).join() === '8,-4,18446744073709551612,0xfffffffffffffffc' &&
    !tip.textContent.includes('Low bytes only') && fitsNumber(), 'sign extend negative constants at all widths');
check(floats().join() === 'NaN,NaN,NaN' && floatLabels().join() === 'Half · 16 bits,Float · 32 bits,Double · 64 bits',
      'reinterpret a signed instruction displacement at all three widths');
check(one('#assembly .code').textContent === original, 'all disassembly text preserved');
signed.blur();
check(tip.hidden, 'close a preview when focus moves');
click('#settings');
const delay = el('settings-preview-delay'), size = el('settings-preview-lines'), mode = el('settings-preview-mode');
el('settings-query').value = 'hover';
el('settings-query').dispatchEvent(new Event('input'));
check(mode.offsetWidth && delay.offsetWidth && size.offsetWidth &&
    el('settings-dialog').scrollWidth <= el('settings-dialog').clientWidth, 'search preview settings');
delay.value = '0';
size.value = '3';
click('#settings-apply');
pointer(caller,'pointerover','touch');
check(tip.hidden, 'touch remains available for navigation');
pointer(caller);
check(!tip.hidden && lines().length === 3 && fits(), 'instant hover at selected size');
await navigate(() => caller.click());
check(tip.hidden && el('name').textContent === 'main' && el('status').textContent === '0x1002267',
      'follow the original reference while previewing');
const callee = all('#source a').find(node => node.textContent === 'gcd');
const scalar = all('#source .Number').find(node => node.textContent === '84');
const source = one('#source .code').textContent;
pointer(callee);
check(one('#code-preview p').textContent === 'unsigned gcd(unsigned a, unsigned b)' &&
    tip.textContent.includes('0x1001f40') && lines().some(line => line.includes('a % b;')),
    'linked pseudocode includes the signature, destination and body');
press('Escape');
const target = entries[0], savedSource = target.source;
target.source = {Refused:{refusal:{message:'unavailable'}}};
pointer(callee);
check(lines()[0].startsWith('0x1001f40') && tip.textContent.includes('Pseudocode unavailable'),
      'fall back to the assembly at the destination');
press('Escape');
target.source = savedSource;
const bodyText = savedSource.Recovered.text;
const prefix = '// 測試 <img>\n';
savedSource.Recovered.text = {text:prefix + bodyText.text,spans:bodyText.spans.map(s =>
    ({...s,from:s.from + encoder.encode(prefix).length,to:s.to + encoder.encode(prefix).length}))};
pointer(callee);
check(one('#code-preview p').textContent.startsWith('unsigned gcd(') && !tip.textContent.includes('測試') &&
      !tip.querySelector('img'), 'find the function declaration after a multibyte comment');
savedSource.Recovered.text = bodyText;
scalar.focus();
check(values().join() === '84,0x54,0o124,0b1010100,T', 'numeric bases and printable ASCII');
check(widthValues(1).join() === '2,84,84,0x0054,BE ·T,LE T·' && tip.textContent.includes('little-endian'),
      'pad the bytes before reversing their order for ASCII');
const literal = scalar.textContent;
function inspect(encoded) {
    scalar.blur();
    scalar.textContent = encoded;
    scalar.focus();
}
const colors = () => all('.packed-colors code').map(node => node.textContent);
const formats = () => all('.packed-colors b').map(node => node.textContent);
const colorFits = () => one('.packed-colors').getBoundingClientRect().bottom <= tip.getBoundingClientRect().bottom;
const page = key => scalar.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true}));
for (const theme of ['light','dark']) {
    click('#settings');
    const palette = el('settings-theme');
    palette.value = theme;
    palette.dispatchEvent(new Event('change',{bubbles:true}));
    click('#settings-apply');
    inspect('0x478da003');
    check(document.documentElement.dataset.theme === theme && fitsNumber() && colorFits() &&
          formats().join() === 'RGB565*,RGB24*,RGBA32,BGRA32' &&
          colors().join() === '#A50018,#8DA003,#478DA003,#A08D4703',
          theme + ' packed colors preserve alpha and use the least significant bytes');
    const samples = all('.packed-colors [role=img]');
    check(scalar.getAttribute('aria-describedby') === tip.id && document.activeElement === scalar &&
          !tip.querySelector('[tabindex]') && one('.packed-colors strong').textContent.includes('high bits first') &&
          samples[1].getAttribute('aria-label') === 'RGB24, low 24 bits only, #8DA003' &&
          samples[3].getAttribute('aria-label') === 'BGRA32, #A08D4703', 'read order, truncation and colors without sight');
    const chips = all('.packed-colors .swatch');
    check(chips.length === 4 && chips.every(chip => chip.offsetWidth && chip.offsetHeight) &&
          getComputedStyle(chips[0],'::before').backgroundColor === 'rgb(165, 0, 24)' &&
          getComputedStyle(chips[3]).backgroundImage.includes('conic-gradient') &&
          getComputedStyle(chips[3],'::before').backgroundColor.startsWith('rgba(160, 141, 71, 0.'),
          theme + ' renders an opaque swatch and a translucent overlay on a checkerboard');
}
for (const [encoded,rgb] of [['0xf800','#FF0000'],['0x07e0','#00FF00'],['0x001f','#0000FF'],
                             ['0x478d','#42F36B'],['0x8d47','#8CAA39'],['-1','#FFFFFF']]) {
    inspect(encoded);
    check(colors()[0] === rgb && formats()[0] === 'RGB565', 'expand five and six bits for ' + encoded);
}
inspect('-4');
check(colors().join() === '#FFFFE7,#FFFFFC,#FFFFFFFC,#FFFFFFFC' && !formats().join().includes('*'),
      'small negative literals preserve sign bits at every color width');
inspect('-8388608');
check(formats().join() === 'RGB565*,RGB24,RGBA32,BGRA32' && colors()[1] === '#800000',
      'the signed 24-bit minimum fits');
inspect('-8388609');
check(formats()[1] === 'RGB24*' && colors()[1] === '#7FFFFF', 'negative 24-bit overflow');
inspect('0xffffff');
check(formats()[1] === 'RGB24' && colors()[2] === '#00FFFFFF', 'unsigned 24-bit limit and leading zeros');
inspect('0x1000000');
check(formats()[1] === 'RGB24*' && colors().join() === '#000000,#000000,#01000000,#00000100',
      '24-bit overflow and zero alpha');
inspect('0x' + '1'.repeat(140) + '478da003');
check(colors().join() === '#A50018,#8DA003,#478DA003,#A08D4703' && formats().every(s => s.endsWith('*')) &&
      fitsNumber() && !page('PageDown') && tip.scrollTop > 0 && document.activeElement === scalar,
      'long integers keep exact low bits and let keyboard users scroll inside the preview');
check(!page('PageUp') && tip.scrollTop === 0, 'return to the top without moving the code cursor');
press('Escape');
check(tip.hidden && !scalar.hasAttribute('aria-describedby'), 'dismiss packed colors with Escape');
inspect('0x41424344');
check(widthValues(0).join() === '1*,68,68,0x44,BE D,LE D' &&
    widthValues(1).join() === '2*,17220,17220,0x4344,BE CD,LE DC' &&
    widthValues(2).join() === '4,1094861636,1094861636,0x41424344,BE ABCD,LE DCBA' &&
    tip.textContent.includes('Low bytes only') && fitsNumber(), 'truncate low bytes and show both ASCII byte orders');
inspect('0x3c696d673e20007f');
check(widthValues(3)[4] === 'BE <img>␣··' && !tip.querySelector('img') && fitsNumber(),
      'ASCII markup stays inert and spaces are distinct from nonprintable bytes');
inspect('255');
check(widthValues(0).join() === '1,-1,255,0xff,BE ·,LE ·' && !tip.textContent.includes('Low bytes only'),
      'an exact unsigned value can have a negative signed interpretation');
inspect('-129');
check(widthValues(0).slice(0,4).join() === '1*,127,127,0x7f' && widthValues(1)[0] === '2',
      'flag a negative value below the signed minimum');
inspect('INT64_MIN');
check(widthValues(3).slice(0,4).join() === '8,-9223372036854775808,9223372036854775808,0x8000000000000000' &&
      fitsNumber(), 'signed minimum at full precision inside the viewport');
check(floats().join() === '0.0,0.0,-0.0', 'keep the sign of binary64 zero');
inspect('0xffffffffffffffffull');
check(widthValues(3).slice(0,4).join() === '8,-1,18446744073709551615,0xffffffffffffffff' &&
      fitsNumber(), 'unsigned maximum is not truncated at eight bytes');
inspect('(unsigned __int128)0x10000000000000041');
check(values()[0] === '18446744073709551681' &&
      widthValues(3).join() === '8*,65,65,0x0000000000000041,BE ·······A,LE A·······' &&
      fitsNumber(), 'wider constants retain their exact value above truncated readings');
inspect('(unsigned __int128)0x13ff0000000000001');
check(floats().join() === '0.000000059604644775390625,1e-45,1.0000000000000002' &&
      widthValues(1)[0] === '2*' && widthValues(2)[0] === '4*' && widthValues(3)[0] === '8*' &&
      floatLabels().join() === 'Half · low 16 bits,Float · low 32 bits,Double · low 64 bits' &&
      fitsNumber() && floatFits(), 'retain the low bit beyond JS integer precision and explain each truncation');
for (const [encoded,half] of [
    ['0','0.0'],['0x8000','-0.0'],['-32768','-0.0'],
    ['0x0001','0.000000059604644775390625'],['0x8001','-0.000000059604644775390625'],
    ['0x03ff','0.000060975551605224609375'],['0x0400','0.00006103515625'],
    ['0x0401','0.000061094760894775390625'],['0x3555','0.333251953125'],
    ['0x3e00','1.5'],['0xbe00','-1.5'],['0x4900','10'],
    ['0x7bff','65504'],['0xfbff','-65504'],['0x7c00','inf'],['0xfc00','-inf'],
    ['0x7c01','NaN'],['0x7e00','NaN'],['0xffff','NaN']
]) {
    inspect(encoded);
    check(floats()[0] === half && floatLabels()[0] === 'Half · 16 bits' && fitsNumber() && floatFits() &&
          tip.scrollTop === 0, 'exact binary16 reading for ' + encoded + ' is ' + half);
}
inspect('0x18000');
check(floats()[0] === '-0.0' && floatLabels().join() === 'Half · low 16 bits,Float · 32 bits,Double · 64 bits' &&
      scalar.getAttribute('aria-describedby') === tip.id && document.activeElement === scalar,
      'keyboard preview marks only the truncated half and preserves negative zero');
inspect('-32769');
check(floats()[0] === 'NaN' && floatLabels()[0] === 'Half · low 16 bits', 'negative overflow into binary16');
for (const [encoded,single,double] of [
    ['0x3fc00000','1.5','5.28426686e-315'],
    ['0x3ff8000000000000','0.0','1.5'],
    ['0x3f8ccccd','1.1','5.26768877e-315'],
    ['1','1e-45','5e-324'],
    ['0x80000000','-0.0','1.0609978955e-314'],
    ['0x7ff0000000000000','0.0','inf'],
    ['0xfff0000000000000','0.0','-inf'],
    ['0x7ff000007f800000','inf','NaN'],
    ['0xfff00000ff800000','-inf','NaN'],
    ['0x7fc01234','NaN','1.0589279363e-314'],
    ['0x7fefffffffffffff','NaN','1.7976931348623157e+308']
]) {
    inspect(encoded);
    check(floats().slice(1).join() === single + ',' + double && fitsNumber() && floatFits() && tip.scrollTop === 0,
          'IEEE 754 bits ' + encoded + ' read as ' + floats().join());
}
for (const [encoded,decimal] of [
    ['0xffffffffffffffffull','18446744073709551615'], ['INT64_MIN','-9223372036854775808'],
    ['077','63'], ['0b101','5'], ["'Z'",'90'], ['(unsigned __int128)0xfull','15'],
    ['(-0x7fffffff - 1)','-2147483648'], ['(-2147483647 - 1)','-2147483648'],
    ['(-0x7fffffffffffffffll - 1)','-9223372036854775808'],
    ['(-9223372036854775807ll - 1)','-9223372036854775808'],
    ['(-9223372036854775807LL - 1)','-9223372036854775808']
]) {
    inspect(encoded);
    check(!tip.hidden && values()[0] === decimal,'literal ' + encoded);
}
scalar.blur();
scalar.textContent = '1+2';
scalar.focus();
check(tip.hidden, 'ignore unsupported expressions rather than evaluating them');
scalar.textContent = literal;
click('#settings');
mode.value = 'off';
click('#settings-cancel');
pointer(callee);
check(!tip.hidden && lines().length === 3,'cancel discards preview changes');
click('#settings');
mode.value = 'focus';
click('#settings-apply');
check(tip.hidden,'returning focus from settings dismisses the previous preview');
pointer(callee);
check(tip.hidden,'focus-only mode ignores pointer movement');
callee.focus();
check(!tip.hidden && fits(), 'focus-only mode still explains calls');
click('#settings');
mode.value = 'off';
click('#settings-apply');
pointer(callee);
callee.focus();
check(tip.hidden && !scalar.hasAttribute('tabindex'), 'disable both previews and extra tab stops');
click('#settings');
click('#settings-reset-previews');
click('#settings-apply');
scalar.focus();
check(!tip.hidden && values()[0] === '84' && one('#source .code').textContent === source, 'restore preview defaults');
"""
