// Sources > App: the Juk3box Helper iPhone app (jb-source-helper). Phones
// pair from the app itself, with a code on the cabinet; here: which may
// pair, each phone (rename, sync, forget) and waking the app over Bluetooth.
// An Apple TV can't be woken that way: the jukebox opens its app instead,
// once the Apple TV trusts it (a code on the TV, typed here; tv.py).
// The jukebox's own name is the Setup page's.

import { get, post } from '../api.js';
import { button, clear, confirmDialog, emptyState, field, h, icon, modal, pageHeader, showError, switchControl, toast } from '../ui.js';

let timer = null;
let body = null;
let lastJson = '';
let tvDialog = null;      // the open "type the TV's code" dialog: { status, input, close }
let lastTv = {};          // jukebox/jb-source-helper/tv, as last read

export async function show(main) {
  body = h('div.stack');
  lastJson = '';
  clear(main, pageHeader('App', 'Phones that play their Apple Music library through the Juk3box Helper app, sent to the cabinet over AirPlay. Beside Bluetooth, not instead of it.'), body);
  await refresh();
  timer = setInterval(refresh, 2000);
}

export function leave() {
  clearInterval(timer);
  timer = null;
  tvDialog?.close();
}

async function refresh() {
  let data;
  try {
    data = await get('/api/sources');
  } catch (e) {
    clear(body, h('div.notice.danger', icon('circle-alert'), h('span', e.message)));
    return;
  }
  // Only on a change: a re-render would close an open rename box's focus.
  lastTv = data.helper_tv || {};
  if (tvDialog) tvDialogUpdate(lastTv);
  const json = JSON.stringify(data);
  if (body?.isConnected && json !== lastJson) {
    lastJson = json;
    render(data);
  }
}

async function act(action, payload, done) {
  try {
    await post(`/api/helper/${action}`, payload);
    if (done) toast(done, 'ok');
    lastJson = '';
    await refresh();
  } catch (e) {
    showError(e);
  }
}

function when(t) {
  const d = new Date(t * 1000);
  return `${d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}, ${d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })}`;
}

function rename(title, current, onSave) {
  const input = h('input', { type: 'text', value: current || '', maxLength: 40, required: true });
  modal({
    title,
    body: field('Name', input),
    actions: [
      { label: 'Cancel' },
      { label: 'Save', variant: 'primary', onclick: () => { if (!input.value.trim()) return false; onSave(input.value.trim()); } },
    ],
  });
  input.select();
}

// Apple TV: the jukebox opens the app (tv.py) -------------------------------

const TV_TEXT = {
  starting: 'Asking the Apple TV for a code…',
  code: 'Type the 4-digit code showing on the TV. (Turn the TV on to see it.)',
  paired: 'Done. The jukebox will open the app on this Apple TV whenever it needs it.',
};

function tvSetUp(p) {
  const name = p.name || 'Apple TV';
  const input = h('input', { type: 'text', inputmode: 'numeric', maxLength: 4, pattern: '[0-9]*', autocomplete: 'off',
    placeholder: '0000', style: 'font-size:1.6rem;letter-spacing:.4em;width:8ch;text-align:center' });
  const status = h('p', TV_TEXT.starting);
  let finished = false;
  const send = async () => {
    const pin = input.value.trim();
    if (!/^[0-9]{4}$/.test(pin)) { toast('The 4-digit code on the TV, please.', 'error'); return false; }
    try { await post('/api/helper/tv_pin', { pin }); } catch (e) { showError(e); }
    status.textContent = 'Checking the code…';
    return false;           // stays open until the jukebox says how it went
  };
  input.addEventListener('keydown', e => { if (e.key === 'Enter') send(); });
  const m = modal({
    title: `Let the jukebox open the app on ${name}`,
    body: h('div.stack',
      h('p.muted', `When ${name} is the source, the jukebox opens the Juk3box app on it if it isn't already open, `
        + 'and when a song or Apple Music list needs it. It takes over whatever is on the TV.'),
      status, field('Code', input)),
    onClose: () => { tvDialog = null; if (!finished) post('/api/helper/tv_cancel', {}).catch(() => {}); },
    actions: [{ label: 'Cancel' }, { label: 'Pair', variant: 'primary', onclick: send }],
  });
  // Only this attempt's states count, not the last one's (each has its own `since`).
  tvDialog = { status, input, close: m.close, device: p.device_id, before: lastTv.since,
    done: () => { finished = true; } };
  post('/api/helper/tv_pair', { device_id: p.device_id }).catch(e => { showError(e); m.close(); });
}

function tvDialogUpdate(tv) {
  const d = tvDialog;
  if (tv.device_id !== d.device || !tv.since || tv.since === d.before) return;   // not this attempt's yet
  if (tv.state === 'failed') {
    d.status.textContent = tv.message || 'That didn\'t work. Close this and try again.';
    d.done();
  } else if (tv.state === 'paired') {
    d.done();
    toast(TV_TEXT.paired, 'ok');
    d.close();
  } else if (TV_TEXT[tv.state] && d.status.textContent !== 'Checking the code…') {
    d.status.textContent = TV_TEXT[tv.state];
  }
}

function phoneRow(p, data) {
  const id = `helper:${p.device_id}`;
  const active = data.source?.active?.id === id;
  const status = [
    active ? 'Has the jukebox' : p.reachable ? 'Here' : 'Not here',
    p.awake ? 'app open'
      : p.opens_app ? 'app closed, the jukebox opens it when needed'
      : p.tv ? 'app closed: open it on the TV, or let the jukebox open it'
      : p.reachable ? 'app asleep, woken for a pick' : p.last_seen ? `last seen ${when(p.last_seen)}` : null,
    p.songs ? `${p.songs} songs${p.synced_at ? `, read ${when(p.synced_at)}` : ''}` : 'library not read yet',
  ].filter(Boolean).join(' · ');
  const name = p.name || 'iPhone';
  return h('div.card.card-pad.phone-row',
    h('div.stat-icon', icon(p.tv ? 'tv' : 'smartphone')),
    h('div.phone-text', h('div.stat-value', name), h('div.stat-sub', status)),
    h('div.phone-actions',
      p.tv && !p.opens_app ? button('Let the jukebox open the app', { onclick: () => tvSetUp(p) }, 'power') : null,
      p.tv && p.opens_app ? button('Stop opening the app', { onclick: async () => {
        const ok = await confirmDialog(`Stop opening the app on ${name}?`,
          `The jukebox won't open the Juk3box app on ${name} any more; picks play only while it's open on the TV. You can set it up again any time.`,
          { confirm: 'Stop' });
        if (ok) act('tv_forget', { device_id: p.device_id }, `The jukebox won't open the app on ${name}.`);
      } }, 'power') : null,
      active ? null : button('Use', { variant: p.reachable ? 'primary' : '', onclick: async () => {
        try { await post('/api/sources/use', { id }); toast(`Switched to ${name}.`, 'ok'); } catch (e) { showError(e); }
      } }),
      active && p.reachable ? button('Sync now', { onclick: () => act('sync', {}, `Reading ${name}'s library again…`) }, 'refresh-cw') : null,
      button('Rename', { onclick: () => rename(`Rename ${name}`, name, n => act('rename', { device_id: p.device_id, name: n }, `Renamed to ${n}.`)) }, 'pencil'),
      button('Forget', {
        variant: 'danger',
        onclick: async () => {
          const ok = await confirmDialog(`Forget ${name}?`,
            'The app is unpaired, and its songs, playlists and plays are removed from the jukebox. Pair it again from the app (turn on "Allow new phones to pair" first).',
            { confirm: 'Forget', danger: true });
          if (ok) act('forget', { device_id: p.device_id }, `Forgot ${name}.`);
        },
      }, 'trash-2')));
}

function switchRow(iconName, title, sub, on, onChange) {
  return h('div.card.card-pad.phone-row',
    h('div.stat-icon', icon(iconName)),
    h('div.phone-text', h('div.stat-value', title), h('div.stat-sub', sub)),
    switchControl(on, onChange, on ? 'On' : 'Off'));
}

function render(data) {
  const s = data.helper_settings || {};
  const phones = data.helper?.phones || [];
  clear(body,
    data.bus ? null : h('div.notice.warn', icon('circle-alert'),
      h('span', 'The admin can\'t reach the jukebox right now, so this may be out of date.')),
    h('h2', 'Phones'),
    phones.length ? h('div.stack', phones.map(p => phoneRow(p, data)))
      : emptyState('smartphone', 'No phones yet', 'Install Juk3box Helper on an iPhone and open it on the same Wi-Fi: a code shows on the cabinet to type in the app.'),
    h('h2', 'Settings'),
    switchRow('lock', 'Allow new phones to pair',
      s.allow_pairing ? 'On: an app that finds the jukebox shows a pairing code on the cabinet. It turns off by itself once a phone pairs.'
        : 'Off: only phones already paired can connect. Strangers\' apps are told pairing is off, and nothing shows on the cabinet.',
      !!s.allow_pairing, v => act('settings', { allow_pairing: v }, v ? 'New phones can pair (until one does).' : 'Pairing is off.')),
    switchRow('bluetooth', 'Wake the app over Bluetooth',
      s.ble !== false ? 'On: a pick wakes the app when iOS has put it to sleep, so the phone can stay in a pocket.'
        : 'Off: picks play only while the app is open on the phone.',
      s.ble !== false, v => act('settings', { ble: v }, v ? 'Bluetooth wake-up is on.' : 'Bluetooth wake-up is off.')),
    h('p.muted', 'The jukebox\'s own name, which phones see, is on the ', h('a', { href: '#/setup' }, 'Setup'), ' page.'));
}
