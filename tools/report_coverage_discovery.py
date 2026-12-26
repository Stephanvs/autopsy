"""Verify recorded leftover-code decisions in the offline coverage dialog."""

FIXTURE = "stripped"

CHECKS = r"""
const gaps = report.coverage.regions[2].gaps;
const inside = '0x' + (BigInt(gaps[1].start) + 1n).toString(16);
const literal = '測試 <img src=x onerror=window.bad=true>\u202e ' + 'x'.repeat(160);
const decisions = [
    {at:gaps[0].start, accepted:false, reason:literal},
    {at:'0x1002040', accepted:true, reason:'Matches a known function start.'},
    {at:inside, accepted:false, reason:'Inside the second gap.'},
    {at:gaps.at(-1).start, accepted:true, reason:'A previously accepted candidate.'},
    ...Array.from({length:26}, (_, i) => ({
        at:'0x' + (0x2000000 + i).toString(16), accepted:true, reason:'Additional candidate ' + i
    }))
];
report.coverage.discovery = {decisions, truncated:true};
click('[data-layout=source]');
click('#coverage');
const dialog = el('coverage-dialog'), box = el('discovery'), list = el('decision-list');
const summary = box.querySelector('summary');
check(!box.open && summary.textContent.includes('28 accepted · 2 rejected') &&
      summary.textContent.includes('Partial list'), 'summarize the included decisions before expanding');
summary.click();
check(box.querySelector('.limited').textContent.includes('truncated') && box.textContent.includes('unknown'),
      'explain truncated counts and unknown outcomes');
const rows = () => all('#decision-list .decision');
check(rows().length === 25 && rows()[0].textContent.includes(gaps[0].start) && !rows()[0].querySelector('a') &&
      rows()[1].querySelector('a').textContent.includes('0x1002040'), 'bound rows and link only exported instructions');
check(rows()[0].textContent.includes('測試 <img src=x onerror=window.bad=true>\\u202e') &&
      !box.querySelector('img') && !window.bad, 'keep markup inert and expose directional controls');
check(dialog.scrollWidth <= dialog.clientWidth && list.scrollWidth <= list.clientWidth &&
      list.scrollHeight > list.clientHeight, 'scroll long lists vertically within the dialog');
const region = all('#regions details')[2];
region.querySelector('summary').click();
const notes = Array.from(region.querySelectorAll('.gap'), gap => gap.querySelector('.recorded'));
check(region.querySelector('.exclusion').textContent.includes('Current search rule') &&
      notes[0].textContent.includes('Recorded at the first byte · Rejected') &&
      notes[0].textContent.includes('測試 <img') && !one('#regions img'), 'separate current exclusions from recorded reasons');
check(!notes[1] && notes.filter(Boolean).length === 2 &&
      notes.at(-1).textContent.includes('Accepted · A previously accepted candidate.'),
      'match exactly the first byte, ignoring interior and missing addresses');
const controls = all('#discovery .group button');
check(controls.map(b => b.textContent).join() === 'All,Accepted,Rejected' &&
      controls.every(b => b.getAttribute('aria-controls') === list.id), 'label result filters');
controls[1].click();
check(controls[1].getAttribute('aria-pressed') === 'true' && rows().length === 25 &&
      rows().every(row => row.querySelector('.accepted')), 'review accepted entries');
click('#decision-list .paging button:last-child');
check(rows().length === 3 && rows().at(-1).textContent.includes('Additional candidate 25'),
      'page within the filtered results');
controls[2].click();
check(!list.querySelector('.paging') && rows().length === 2 && rows().every(row => row.querySelector('.rejected')) &&
      rows()[1].textContent.includes('Inside the second gap.'), 'reset pagination and review rejected entries');
controls[0].click();
check(rows().length === 25 && !list.scrollTop && region.open && dialog.scrollWidth <= dialog.clientWidth,
      'restore all decisions without disturbing the expanded region');
await navigate(() => rows()[1].querySelector('a').click());
check(!dialog.open && el('name').textContent === 'puts' && el('assembly').offsetHeight &&
      el('status').textContent === '0x1002040', 'open the recorded instruction from source-only layout');
click('#coverage');
check(box.open && region.open && all('#discovery').length === 1, 'preserve both disclosures across navigation');
"""

RECORDED = r"""
const actual = JSON.parse(el('data').textContent).coverage.discovery;
click('#coverage');
check(actual && !actual.truncated && actual.decisions.length === 1 &&
      actual.decisions[0].at === '0x1001b60' && actual.decisions[0].accepted === false,
      'the stripped sample records one rejected candidate');
click('#discovery summary');
const row = one('#decision-list .decision');
check(one('#discovery summary').textContent.includes('0 accepted · 1 rejected') &&
      !one('#discovery .group') && !one('#discovery .limited'), 'summarize the complete single-outcome scan');
check(row.querySelector('b').textContent === 'Rejected' && row.textContent.includes('0x1001b60') &&
      row.querySelector('.reason').textContent === actual.decisions[0].reason && !one('#regions .recorded'),
      'a recorded candidate outside the current gaps still appears in the project list');
"""

UNAVAILABLE = r"""
report.coverage.discovery = null;
click('#coverage');
check(el('discovery').textContent.includes('unavailable') && !el('decision-list') && !one('#regions .recorded'),
      'unavailable decisions never turn into rejections');
"""

EMPTY = r"""
const actual = JSON.parse(el('data').textContent).coverage.discovery;
click('#coverage');
check(actual && !actual.truncated && !actual.decisions.length, 'the unoptimized sample completed with no candidates');
check(el('discovery').textContent.includes('No leftover code decisions were recorded') &&
      !el('decision-list') && !one('#regions .recorded'), 'distinguish a completed empty scan');
"""

EXTRA_PROBES = {
    "coverage-recorded": (FIXTURE, RECORDED),
    "coverage-unavailable": (FIXTURE, UNAVAILABLE),
    "coverage-no-decisions": ("coverage-selected", EMPTY),
}
