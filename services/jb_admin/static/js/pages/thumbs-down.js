// Thumbs Down: the songs given a thumbs down on the cabinet's Now Playing
// card. They stay out of shuffle and albums, and are skipped when the
// thumbs down is given; someone can still pick one on the keypad. Clear
// takes the thumbs down off (as pressing it again on the card does).

import { get, post } from '../api.js';
import { button, clear, emptyState, h, icon, pageHeader, showError, toast } from '../ui.js';

let timer = null;
let body = null;
let lastJson = '';

export async function show(main) {
  body = h('div.stack');
  clear(main,
    pageHeader('Thumbs Down', 'Songs given a thumbs down on the cabinet\'s Now Playing card. They don\'t come up in shuffle or albums. Someone can still pick one on the keypad.'),
    body);
  lastJson = '';
  await refresh();
  timer = setInterval(refresh, 3000);
}

export function leave() {
  clearInterval(timer);
  timer = null;
}

async function refresh() {
  let data;
  try {
    data = await get('/api/thumbs-down');
  } catch (e) {
    clear(body, h('div.notice.danger', icon('circle-alert'), h('span', e.message)));
    return;
  }
  const json = JSON.stringify(data);
  if (json === lastJson || !body?.isConnected) return;
  lastJson = json;
  if (!data.songs.length) {
    clear(body, emptyState('thumbs-down', 'No thumbs downs',
      'Open Now Playing on the cabinet and press Thumbs down to keep a song from coming up again.'));
    return;
  }
  clear(body, h('div.card', h('ul.list', data.songs.map(song => h('li',
    icon('thumbs-down'),
    h('span', { style: { flex: 1, minWidth: 0 } },
      h('strong', song.title),
      song.artist ? h('span.muted', ` · ${song.artist}`) : null),
    button('Clear', { variant: 'small', onclick: () => clearOne(song) }, 'rotate-ccw'))))));
}

async function clearOne(song) {
  try {
    await post('/api/thumbs-down/clear', { title: song.title, artist: song.artist ?? null });
    toast(`${song.title} can come up again.`, 'ok');
    setTimeout(refresh, 800);
  } catch (e) {
    showError(e);
  }
}
