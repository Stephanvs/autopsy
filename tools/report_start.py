"""Verify opt-in opening preferences, including ordinary links and visit replay."""

CHECKS = r"""
const startKey = 'gutted.start.v1:' + location.pathname;
const saved = () => JSON.parse(localStorage.getItem(startKey));
const dialog = el('settings-dialog'), choice = el('settings-start'), field = el('settings-start-name');
const info = el('settings-start-status');
const main = functions.find(row => row.name === 'main');
const first = functions[0];
function chooseStart(mode) {
    choice.value = mode;
    choice.dispatchEvent(new Event('change'));
}
function openStart() {
    click('#settings');
    el('settings-query').value = 'starting location';
    el('settings-query').dispatchEvent(new Event('input'));
}
// Run the actual startup hooks with a fresh URL without losing the browser probe on reload.
function reopen(hash='') {
    history.replaceState(null,'',location.href.split('#')[0] + hash);
    reportStart.initialize();
    window.navigate();
}
check(!saved() && !location.hash && el('name').textContent === first.name, 'default respects export order');
openStart();
check(choice.value === 'first' && choice.offsetWidth && !field.offsetWidth, 'find the start preference');
chooseStart('name');
check(field.offsetWidth && field.value === 'main' && dialog.scrollWidth <= dialog.clientWidth &&
      one('#settings-dialog .content').scrollWidth <= one('#settings-dialog .content').clientWidth,
      'named preference fits the dialog');
click('#settings-cancel');
check(!saved(), 'cancel leaves no browser preference');
openStart();
chooseStart('name');
field.value = 'missing <img>';
click('#settings-apply');
check(dialog.open && document.activeElement === field && info.textContent.includes('exact') && !saved(),
      'a missing function keeps the draft open');
field.value = 'main';
click('#settings-apply');
check(!dialog.open && saved().name === 'main' && el('name').textContent === first.name,
      'save the exact function without moving the open report');
const lengthBefore = history.length;
reopen();
check(location.hash === main.href && el('name').textContent === 'main' && history.length === lengthBefore,
      'restore a named function without a second browser history stop');
const bookmark = first.href + '/0x1001f55';
reopen(bookmark);
check(location.hash === bookmark && el('status').textContent === '0x1001f55' && saved().name === 'main',
      'explicit instruction links override the named preference');
openStart();
chooseStart('last');
click('#settings-apply');
check(saved().entry === first.at && saved().at === '0x1001f55', 'capture the current instruction when opting in');
const cmp = all('#assembly .Keyword').find(node => node.textContent === 'CMP');
cmp.click();
check(saved().at === cmp.dataset.at && location.hash === bookmark, 'remember line selections without URL changes');
press('[',true);
check(saved().at === '0x1001f55', 'report Back updates the location');
press(']',true);
check(saved().at === cmp.dataset.at, 'report Forward updates the location');
reopen();
check(location.hash === first.href + '/' + cmp.dataset.at && one('#assembly .active').textContent.includes('CMP'),
      'restore the exact instruction');
await navigate(() => { location.hash = main.href; });
check(saved().entry === main.at && !saved().at, 'an ordinary function visit clears the old instruction');
openStart();
chooseStart('lowest');
click('#settings-apply');
const lowest = functions.reduce((a,b) => BigInt(a.at) < BigInt(b.at) ? a : b);
reopen();
check(location.hash === lowest.href && el('address').textContent === lowest.at, 'lowest offset in the export');
openStart();
click('#settings-reset-start');
click('#settings-cancel');
check(saved().mode === 'lowest', 'cancel a pending reset');
openStart();
click('#settings-reset-start');
click('#settings-apply');
reopen();
check(!saved() && !location.hash && el('name').textContent === first.name, 'reset removes the preference');

for (const raw of ['{',JSON.stringify({mode:'name',name:'missing'}),
        JSON.stringify({mode:'last',entry:first.at,at:'0xdeadbeef'}),
        JSON.stringify({mode:'last',entry:main.at,at:'0x1001f55'})]) {
    localStorage.setItem(startKey,raw);
    reopen();
    openStart();
    check(!saved() && !location.hash && choice.value === 'first' && info.textContent.includes('Removed'),
          'clear stale or malformed choices and explain the fallback');
    click('#settings-cancel');
}
const {getItem,setItem} = Storage.prototype;
try {
    Storage.prototype.getItem = () => { throw new DOMException('Denied','SecurityError'); };
    reopen();
    openStart();
    check(info.textContent.includes('unavailable') && el('name').textContent === first.name,
          'blocked storage still opens the first exported function');
    Storage.prototype.getItem = getItem;
    Storage.prototype.setItem = () => { throw new DOMException('Full','QuotaExceededError'); };
    chooseStart('last');
    click('#settings-apply');
    check(dialog.open && info.textContent.includes('could not be updated') && !saved(),
          'failed writes leave the draft open with an explanation');
    click('#settings-cancel');
} finally {
    Storage.prototype.getItem = getItem;
    Storage.prototype.setItem = setItem;
}
"""
