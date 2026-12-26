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
click('#share-close');
search('not-a-function-here');
check(el('share').disabled && downloads.length === 1 && written.length === 1, 'no actions on empty results');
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
click('#share-close');
click('#imports');
click('#share');
check(output.value.startsWith('#42\t測試 <img>\t') && !one('#share-dialog img'), 'ordinal and literal library text');
click('#share-close');
functions[0].name = '界'.repeat(30000);
click('#share');
check(!output.value && el('share-copy').disabled && el('share-status').textContent.includes('8 MiB'),
      'bound repeated UTF-8 output without truncating it');
click('#share-csv');
check(downloads.length === 1, 'oversize CSV refused without a partial download');
toggle('name');
check(output.value.split('\n').length === 101 && !el('share-copy').disabled, 'recover by omitting one column');
click('#share-close');
'''
