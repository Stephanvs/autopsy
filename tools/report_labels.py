"""Verify that local gotos in optimized code lead to real definitions."""

FIXTURE = "stripped"

CHECKS = r"""
const main = entries.find(item => item.listing.name === 'main');
await navigate(() => location.hash = '#' + main.listing.at);
const original = main.source.Recovered.text;
const definitions = new Map(), bytes = encoder.encode(original.text);
for (const s of original.spans) {
    if (s.ink === 'Label') definitions.set(decoder.decode(bytes.subarray(s.from,s.to)),s.from);
}
const links = all('#source a.LabelRef');
check(links.length >= 3 && links.length === original.spans.filter(s => s.ink === 'LabelRef').length,
      'label references rendered as links');
check(links.every(link => definitions.has(link.textContent) &&
      link.hash === '#' + main.listing.at + '/source/' + definitions.get(link.textContent)),
      'each goto targets its own definition');
const jump = links.find(link => link.textContent === 'label_10');
await navigate(() => jump.click());
const here = () => one('#source .active .marked.Label');
check(here()?.textContent === jump.textContent && !here().closest('.row').hidden &&
      !one('#assembly .active'), 'goto selects the label rather than a guessed instruction');
press('Escape');
check(!here(), 'clear selected label');
jump.click();
check(here()?.textContent === jump.textContent, 'repeat the same jump');
await navigate(() => press('[',true));
check(location.hash === '#' + main.listing.at, 'return to the function');
await navigate(() => press(']',true));
check(here()?.textContent === jump.textContent, 'revisit the same label');
click('[data-layout=assembly]');
press('g');
el('jump-field').value = 'main::label_36';
el('jump-field').dispatchEvent(new Event('input'));
const choice = one('#jump-list [aria-selected=true]');
check(choice?.textContent.includes('Code label in main') && el('jump-preview').textContent.startsWith('label_36:'),
      'scoped destination previews the definition');
await navigate(() => choice.click());
check(!el('source').hidden && here()?.textContent === 'label_36', 'jump reveals the hidden code pane');

// Keep a fake definition inside a comment, then cross the 400-line page boundary.
const prefix = '/* 測試 label_1: */', code = prefix + '\ngoto label_1;\n'.padEnd(414,'\n') + 'label_1:;';
const first = encoder.encode(prefix).length, last = encoder.encode(code).length-9;
panes[0] = pane('source',{text:code,spans:[
    {ink:'Comment',from:0,to:first},
    {ink:'LabelRef',from:first+6,to:first+13},
    {ink:'Label',from:last,to:last+7}
]},'');
await navigate(() => click('#source a.LabelRef'));
check(here()?.textContent === 'label_1' && panes[0].start === 400 &&
      location.hash.endsWith('/source/' + last), 'cross pages using UTF-8 byte offsets, ignoring comment text');
"""
