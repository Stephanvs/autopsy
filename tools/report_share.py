"""Verify offline table sharing without writing to the system clipboard or downloading files."""

STUBS = r"""
const written = [], downloads = [];
let denied = false, blob;
Object.defineProperty(navigator,'clipboard',{value:{writeText: async text => {
    if (denied) throw Error('Clipboard permission denied');
    written.push(text);
}}});
URL.createObjectURL = value => { blob = value; return 'blob:null/test'; };
URL.revokeObjectURL = () => {};
const originalClick = HTMLAnchorElement.prototype.click;
HTMLAnchorElement.prototype.click = function() {
    if (!this.download) return originalClick.call(this);
    downloads.push({name:this.download, file:blob});
};
const scope = el('share-scope'), output = el('share-output');
const toggle = key => click('#share-columns input[value="' + key + '"]');
const range = el('share-range');
function chooseScope(value) {
    scope.value = value;
    scope.dispatchEvent(new Event('change'));
}
function chooseRows(value) {
    range.value = value;
    range.dispatchEvent(new Event('input'));
}
"""

CHECKS = STUBS + r'''
click('#share');
check(el('share-dialog').open && document.activeElement === scope, 'share modal focus');
check(scope.value === 'current' && output.value.startsWith('gcd\t0x1001f40\t'), 'current result');
toggle('status');
toggle('at');
check(output.value === 'gcd' && !written.length && !downloads.length, 'preview one cell without copying it');
click('#share-copy');
await Promise.resolve();
check(written.length === 1 && written[0] === 'gcd', 'copy exact cell on request');
toggle('name');
check(!output.value && el('share-copy').disabled && el('share-csv').disabled, 'require a column');
toggle('name');
toggle('at');
click('#share-headings');
check(output.value === 'Function\tAddress\ngcd\t0x1001f40', 'optional text headings');
denied = true;
click('#share-copy');
await Promise.resolve();
check(document.activeElement === output && output.selectionStart === 0 && output.selectionEnd === output.value.length &&
    written.length === 1, 'select text when the browser refuses clipboard access');
click('#share-close');
check(!el('share-dialog').open && el('name').textContent === 'gcd', 'close without navigating');
const original = functions[0].name;
functions[0].name = ' =SUM(2,3) "測試"';
click('#share');
toggle('status');
click('#share-csv');
const csv = downloads[0];
check(csv.name === 'gutted-functions.csv' && csv.file.type.startsWith('text/csv'), 'CSV filename and type');
check(await csv.file.text() === 'Function,Address\r\n"\' =SUM(2,3) ""測試""",0x1001f40',
      'spreadsheet protection, Unicode, commas and embedded quotes');
click('#share-close');
functions[0].name = original;
click('#sort');
click('#sort-apply');
search('i');
const filtered = all('.item span').map(node => node.textContent);
click('#share');
toggle('status');
toggle('at');
check(scope.value === 'all' && scope.options[0].disabled, 'filtered out current row');
check(filtered.length > 1 && output.value === filtered.join('\n'), 'all filtered names in displayed order');
chooseScope('selected');
check(range.offsetWidth && !output.value && el('share-copy').disabled && el('share-csv').disabled,
    'require a row number in selected mode');
chooseRows(filtered.length + ', 1, 1');
const subset = [filtered[0],filtered.at(-1)].join('\n');
check(output.value === subset, 'number only filtered results and keep their sorted order');
denied = false;
click('#share-copy');
await Promise.resolve();
check(written.length === 2 && written[1] === subset, 'copy selected rows in the chosen column');
for (const [invalid,reason] of [
    ['1, 0','1 to'], ['1, 2-' + (filtered.length + 1),'1 to'], ['2 - 1','smaller'],
    ['1,,2','commas'], ['1, 2.5','commas'], ['1, 1-','commas'], ['1,'.repeat(256)+'2','512']
]) {
    chooseRows(invalid);
    click('#share-copy');
    click('#share-csv');
    check(range.getAttribute('aria-invalid') === 'true' && el('share-status').textContent.includes(reason) &&
        !output.value && el('share-copy').disabled && el('share-csv').disabled &&
        written.length === 2 && downloads.length === 1, 'reject the entire row selection for ' + reason);
}
chooseRows('1'.padEnd(512));
check(output.value === filtered[0] && !el('share-copy').disabled && !el('share-csv').disabled,
    'recover after errors and accept the character limit');
chooseScope('all');
check(!range.offsetWidth && output.value === filtered.join('\n'), 'restore all results after choosing a subset');
click('#share-close');
search('not-a-function-here');
check(el('share').disabled && downloads.length === 1 && written.length === 2, 'no actions on empty results');
'''

PAGED = STUBS + r'''
click('#strings');
click('#functions .paging button:last-child');
check(all('.item').length === 1, 'start on the last page');
click('#share');
check(el('share-dialog').scrollWidth <= el('share-dialog').clientWidth, 'share modal fits narrow screen');
check(output.value.split('\n').length === 101 && output.value.includes('"item 100"'), 'include all pages');
click('#share-csv');
const lines = (await downloads[0].file.text()).split('\r\n');
check(lines.length === 102 && lines[1].startsWith('"""測試 <img>""",') && lines[101].startsWith('"""item 100""",'),
      'CSV header and all string uses');
chooseScope('selected');
chooseRows('101, 2, 99 - 101, 100, 2');
toggle('storage');
toggle('name');
toggle('site');
check(output.value === '"測試 <img>"\n"item 98"\n"item 99"\n"item 100"' &&
    el('share-range-note').textContent.includes('4 of 101'), 'overlapping ranges span pages in display order');
check(el('share-dialog').scrollWidth <= el('share-dialog').clientWidth &&
    range.getBoundingClientRect().right <= el('share-dialog').getBoundingClientRect().right, 'fit row picker on phones');
click('#share-csv');
check(downloads[1].name === 'gutted-strings.csv' && await downloads[1].file.text() ===
    'String\r\n"""測試 <img>"""\r\n"""item 98"""\r\n"""item 99"""\r\n"""item 100"""',
    'selected rows and column with CSV quoting and header');
click('#share-close');
click('#imports');
click('#share');
check(scope.value === 'all' && !range.value && !range.offsetWidth, 'clear positions when reopening a different list');
check(output.value.startsWith('#42\t測試 <img>\t') && !one('#share-dialog img'), 'ordinal and literal library text');
click('#share-close');
functions[0].name = '界'.repeat(30000);
click('#share');
check(!output.value && el('share-copy').disabled && el('share-status').textContent.includes('8 MiB'),
      'bound repeated UTF-8 output without truncating it');
click('#share-csv');
check(downloads.length === 2, 'oversize CSV refused without a partial download');
toggle('name');
check(output.value.split('\n').length === 101 && !el('share-copy').disabled, 'recover by omitting one column');
click('#share-close');
'''

EXTRA_PROBES = {"share-paged": ("paged", PAGED, "390,844")}
