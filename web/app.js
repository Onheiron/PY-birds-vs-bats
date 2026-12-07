// BVB site (docs/publishing.md, "The site"): the leaderboards of every season for everyone; for
// the admins (admins/<uid> in Firestore), the features and their flags, the versions with the
// flags planned for them, and the rollouts. Firestore rules (firestore.rules) decide who reads
// and writes what; the workflows (Rollout, Release) are started by the Cloudflare Worker
// (cloudflare/verifier-worker.js), which checks the admin's token.
import { initializeApp } from 'https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js';
import {
  getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signOut,
} from 'https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js';
import {
  getFirestore, doc, getDoc, getDocs, setDoc, deleteDoc, collection, query, where,
  getCountFromServer, serverTimestamp,
} from 'https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js';
import { WORKER_URL } from './config.js';

const app = initializeApp({
  apiKey: 'AIzaSyAmAn2UPtoFXJMniP9d68juw-OC4KmGHmE', // the game's public web key
  authDomain: 'birds-vs-bats.firebaseapp.com',
  projectId: 'birds-vs-bats',
});
const auth = getAuth(app);
const db = getFirestore(app);
const $ = (id) => document.getElementById(id);
const PREFIX = { canary: 'canary-', beta: 'beta-', release: '' };
// The ALL TIME leaderboards before the seasons: up to 2.7.5 (all-, alpha-all-) and 2.7.6 (r28-all-)
const LEGACY = {
  release: [['all-', 'Fino alla 2.7.5 (di sempre)'], ['r28-all-', '2.7.6 (di sempre)']],
  beta: [['beta-r28-all-', '2.7.6b1 (di sempre)']],
  canary: [['alpha-all-', 'Alpha fino alla 2.7.5a2 (di sempre)'], ['canary-r28-all-', 'Canary 2.7.6 (di sempre)']],
};
let isAdmin = false;
let features = {}; // name -> {description, canary, beta, release}

// --------------------------------------------------------------------------- helpers

function toast(text) {
  const box = $('toast');
  box.textContent = text;
  box.style.display = 'block';
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { box.style.display = 'none'; }, 6000);
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (value !== undefined && value !== null && value !== false) node.setAttribute(key, value === true ? '' : value);
  }
  for (const child of children.flat()) node.append(child instanceof Node ? child : String(child ?? ''));
  return node;
}

function channelOf(version) {
  if (/\.dev\d+$/.test(version)) return 'canary';
  if (/a\d+$/.test(version)) return 'alpha';
  if (/(b|rc)\d+$/.test(version)) return 'beta';
  return 'release';
}

function day(value) {
  const date = value?.toDate ? value.toDate() : value ? new Date(value) : null;
  return date ? date.toISOString().slice(0, 10) : '';
}

async function dispatch(workflow, inputs) {
  if (!WORKER_URL) throw new Error('WORKER_URL non impostato (variabile del repository)');
  const token = await auth.currentUser.getIdToken();
  const answer = await fetch(`${WORKER_URL}/admin/dispatch`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ workflow, inputs }),
  });
  const body = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(body.error || `Worker ${answer.status}`);
  return body;
}

async function act(label, work) {
  try {
    await work();
    toast(`${label}: fatto`);
  } catch (error) {
    toast(`${label}: ${error.message}`);
  }
}

// --------------------------------------------------------------------------- tabs and sign-in

for (const button of document.querySelectorAll('#tabs button')) {
  button.addEventListener('click', () => {
    for (const other of document.querySelectorAll('#tabs button')) other.classList.toggle('on', other === button);
    for (const tab of document.querySelectorAll('.tab')) tab.classList.toggle('on', tab.id === button.dataset.tab);
    if (button.dataset.tab === 'rollout') loadRollout();
    if (button.dataset.tab === 'versions') loadVersions();
  });
}

onAuthStateChanged(auth, async (user) => {
  const who = $('who');
  who.replaceChildren();
  isAdmin = false;
  if (!user) {
    who.append(el('button', { onclick: () => signInWithPopup(auth, new GoogleAuthProvider()).catch((e) => toast(e.message)) }, 'Accedi con Google'));
  } else {
    who.append(el('span', {}, user.displayName || 'Accesso fatto'), el('button', { class: 'ghost', onclick: () => signOut(auth) }, 'Esci'));
    try {
      isAdmin = (await getDoc(doc(db, 'admins', user.uid))).exists();
    } catch (error) {
      isAdmin = false;
    }
  }
  document.body.classList.toggle('is-admin', isAdmin);
  if (isAdmin) await loadFeatures();
  else document.querySelector('#tabs button[data-tab="boards"]').click();
});

// --------------------------------------------------------------------------- leaderboards (public)

async function loadSeasons() {
  const channel = $('b-channel').value;
  const select = $('b-season');
  select.replaceChildren();
  let seasons = [];
  try {
    const rows = await getDocs(query(collection(db, 'seasons'), where('channel', '==', channel)));
    seasons = rows.docs.map((row) => row.data()).sort((a, b) => b.number - a.number);
  } catch (error) {
    toast(`Stagioni: ${error.message}`);
  }
  for (const season of seasons) {
    select.append(el('option', { value: `${PREFIX[channel]}s${season.number}-` }, `Stagione ${season.number}`));
  }
  for (const [prefix, label] of LEGACY[channel]) select.append(el('option', { value: prefix }, label));
  select.seasons = seasons;
  await loadBoard();
}

async function loadBoard() {
  const channel = $('b-channel').value;
  const season = $('b-season').value;
  const mode = $('b-mode').value;
  const name = (mode === 'normal' ? '' : `${mode}-`) + $('b-difficulty').value;
  const info = ($('b-season').seasons || []).find((s) => `${PREFIX[channel]}s${s.number}-` === season);
  $('season-info').textContent = info
    ? `Dal ${day(info.started)} · regole r${info.replay_version} · versioni ${(info.versions || []).join(', ')}`
    : 'Classifica di prima delle stagioni.';
  const rows = $('b-rows');
  rows.replaceChildren(el('tr', {}, el('td', { colspan: 6, class: 'muted' }, 'Caricamento…')));
  let entries = [];
  try {
    const snap = await getDoc(doc(db, 'boards', `${season}${name}`));
    entries = snap.exists() ? snap.data().entries || [] : [];
  } catch (error) {
    rows.replaceChildren(el('tr', {}, el('td', { colspan: 6 }, `Errore: ${error.message}`)));
    return;
  }
  rows.replaceChildren(...(entries.length ? entries.map((e, i) => el('tr', {},
    el('td', {}, i + 1), el('td', {}, e.name || 'Anonymous'),
    el('td', { class: 'num' }, Number(e.score || 0).toLocaleString('it-IT')), el('td', { class: 'num' }, e.level ?? ''),
    el('td', {}, e.version || ''), el('td', {}, e.date || ''),
  )) : [el('tr', {}, el('td', { colspan: 6, class: 'muted' }, 'Ancora nessuno in questa classifica.'))]));
}

$('b-channel').addEventListener('change', loadSeasons);
for (const id of ['b-season', 'b-mode', 'b-difficulty']) $(id).addEventListener('change', loadBoard);
loadSeasons();

// --------------------------------------------------------------------------- features (admin)

async function loadFeatures() {
  try {
    const rows = await getDocs(collection(db, 'features'));
    features = Object.fromEntries(rows.docs.map((row) => [row.id, row.data()]));
  } catch (error) {
    toast(`Feature: ${error.message}`);
    return;
  }
  const body = $('f-rows');
  const names = Object.keys(features).sort();
  body.replaceChildren(...(names.length ? names.map((name) => {
    const f = features[name];
    const toggle = (lane) => el('input', {
      type: 'checkbox', checked: Boolean(f[lane]), 'aria-label': `${name} ${lane}`,
      onchange: (event) => act(`${name} ${lane}`, () => setDoc(doc(db, 'features', name), {
        ...f, [lane]: event.target.checked,
      }).then(loadFeatures)),
    });
    return el('tr', {},
      el('td', {}, el('code', {}, name)), el('td', {}, f.description || ''),
      el('td', {}, toggle('canary')), el('td', {}, toggle('beta')), el('td', {}, toggle('release')),
      el('td', {}, el('button', {
        class: 'danger',
        onclick: () => confirm(`Eliminare ${name}?`) && act(`Elimina ${name}`, () => deleteDoc(doc(db, 'features', name)).then(loadFeatures)),
      }, 'Elimina')));
  }) : [el('tr', {}, el('td', { colspan: 6, class: 'muted' }, 'Nessuna feature.'))]));
  renderPlanChecks();
}

$('f-new').addEventListener('submit', (event) => {
  event.preventDefault();
  const name = $('f-name').value.trim();
  act(`Nuova feature ${name}`, () => setDoc(doc(db, 'features', name), {
    description: $('f-desc').value.trim(), canary: true, beta: false, release: false, created: serverTimestamp(),
  }).then(() => { $('f-name').value = ''; $('f-desc').value = ''; return loadFeatures(); }));
});

// --------------------------------------------------------------------------- versions (admin)

function renderPlanChecks(planned) {
  const version = $('v-version').value.trim();
  const lane = channelOf(version);
  const box = $('v-flags');
  const names = Object.keys(features).sort();
  box.replaceChildren(...(names.length ? names.map((name) => el('label', {},
    el('input', { type: 'checkbox', name, checked: planned ? Boolean(planned[name]) : Boolean(features[name][lane]) }),
    name)) : [el('span', { class: 'muted' }, 'Nessuna feature: aggiungile in Feature.')]));
}

$('v-version').addEventListener('input', () => renderPlanChecks());

$('v-plan').addEventListener('submit', (event) => {
  event.preventDefault();
  const version = $('v-version').value.trim();
  const flags = Object.fromEntries([...$('v-flags').querySelectorAll('input')].map((box) => [box.name, box.checked]));
  act(`Piano ${version}`, () => setDoc(doc(db, 'versions', version), {
    flags, notes: $('v-notes').value.trim(), planned: serverTimestamp(),
  }).then(loadVersions));
});

async function loadVersions() {
  if (!isAdmin) return;
  let rows;
  try {
    rows = (await getDocs(collection(db, 'versions'))).docs.map((row) => ({ id: row.id, ...row.data() }));
  } catch (error) {
    toast(`Versioni: ${error.message}`);
    return;
  }
  const order = (v) => v.split(/[.a-z]+/).map(Number);
  rows.sort((a, b) => { const x = order(b.id); const y = order(a.id); for (let i = 0; i < 5; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0); return 0; });
  rows = rows.filter((row) => row.season === undefined || channelOf(row.id) !== 'canary').slice(0, 60);
  $('v-rows').replaceChildren(...rows.map((row) => {
    const built = row.season !== undefined;
    const flags = built ? row.features || {} : row.flags || {};
    const on = Object.keys(flags).filter((k) => flags[k]).sort().join(', ') || '—';
    const lane = channelOf(row.id);
    const actions = [];
    if (!built) {
      actions.push(el('button', { class: 'ghost', onclick: () => { $('v-version').value = row.id; $('v-notes').value = row.notes || ''; renderPlanChecks(row.flags); scrollTo(0, 0); } }, 'Modifica'));
      if (lane === 'beta' || lane === 'release') {
        actions.push(el('button', {
          onclick: () => {
            const percent = prompt(`Pubblicare ${row.id} con i flag: ${on}\nPercentuale iniziale del rollout (0-100):`, '0');
            if (percent !== null) act(`Pubblica ${row.id}`, () => dispatch('release', { version: row.id, percent }));
          },
        }, 'Pubblica'));
      }
      actions.push(el('button', { class: 'danger', onclick: () => confirm(`Eliminare il piano ${row.id}?`) && act(`Elimina ${row.id}`, () => deleteDoc(doc(db, 'versions', row.id)).then(loadVersions)) }, 'Elimina'));
    }
    return el('tr', {},
      el('td', {}, row.id), el('td', {}, lane),
      el('td', {}, built ? `pubblicata ${day(row.published)}` : 'pianificata'),
      el('td', {}, built ? row.season : ''), el('td', {}, on), el('td', {}, actions));
  }));
}

// --------------------------------------------------------------------------- rollout (admin)

async function installs(channel, version) {
  const filters = [where('channel', '==', channel)];
  if (version) filters.push(where('version', '==', version));
  return (await getCountFromServer(query(collection(db, 'installs'), ...filters))).data().count;
}

async function loadRollout() {
  if (!isAdmin) return;
  const cards = $('r-cards');
  cards.replaceChildren(el('p', { class: 'muted' }, 'Caricamento…'));
  const out = [];
  for (const channel of ['beta', 'release']) {
    let plan = null;
    let total = 0;
    let onVersion = 0;
    let onPrevious = 0;
    try {
      const snap = await getDoc(doc(db, 'rollout', channel));
      plan = snap.exists() ? snap.data() : null;
      total = await installs(channel);
      if (plan?.version) onVersion = await installs(channel, plan.version);
      if (plan?.previous) onPrevious = await installs(channel, plan.previous);
    } catch (error) {
      out.push(el('div', { class: 'card' }, el('h3', {}, channel), `Errore: ${error.message}`));
      continue;
    }
    const real = total ? Math.round((onVersion / total) * 100) : 0;
    const card = el('div', { class: 'card' }, el('h3', {}, channel === 'beta' ? 'Beta' : 'Release'));
    if (!plan) {
      card.append(el('p', { class: 'muted' }, 'Nessun rollout ancora: parte alla prima pubblicazione.'));
      out.push(card);
      continue;
    }
    card.append(
      el('div', { class: 'kv' },
        el('span', {}, 'Versione'), el('span', {}, plan.version),
        el('span', {}, 'Precedente'), el('span', {}, plan.previous || '—'),
        el('span', {}, 'Rollout'), el('span', {}, `${plan.percent}% dei computer`),
        el('span', {}, 'Installata davvero'), el('span', {}, `${onVersion} su ${total} (${real}%)`),
        el('span', {}, 'Sulla precedente'), el('span', {}, String(onPrevious)),
      ),
      el('div', { class: 'bar', title: `${real}% installata` }, el('div', { style: `width:${real}%` })),
      el('p', { class: 'muted' }, `Obiettivo ${plan.percent}% · installata ${real}%`),
    );
    const percent = el('input', { type: 'number', min: 0, max: 100, value: plan.percent, 'aria-label': 'percentuale' });
    card.append(
      el('div', { class: 'row' }, percent,
        el('button', { onclick: () => act(`${plan.version} al ${percent.value}%`, () => dispatch('rollout', { channel, version: plan.version, percent: percent.value, previous: plan.previous || '' })) }, 'Imposta')),
      el('div', { class: 'row' },
        el('button', { onclick: () => confirm(`Dare ${plan.version} a tutti (100%)?` + (channel === 'release' ? ' Diventa anche la latest e va su PyPI e itch.io.' : '')) && act(`${plan.version} a tutti`, () => dispatch('rollout', { channel, version: plan.version, percent: '100', previous: plan.previous || '' })) }, 'Dai a tutti'),
        plan.previous ? el('button', { class: 'danger', onclick: () => confirm(`Revert forzato: tutti tornano a ${plan.previous}?`) && act(`Revert a ${plan.previous}`, () => dispatch('rollout', { channel, version: plan.previous, percent: '100', previous: plan.version })) }, `Revert a ${plan.previous}`) : '',
      ),
    );
    out.push(card);
  }
  cards.replaceChildren(...out);
}

// --------------------------------------------------------------------------- roadmap (admin)
// A kanban of what comes next: roadmap/<id> {title, description, kind, priority, column, flag,
// target, notes, created, updated}. The columns follow a feature's life (docs/publishing.md, "The
// cycle of a release"): a card whose target version gets a beta moves to "In beta", and to
// "Rilasciate" when the release's rollout reaches 100%.

const COLUMNS = [
  ['ideas', 'Idee'], ['proposed', 'Proposte'], ['approved', 'Approvate'], ['dev', 'In sviluppo'],
  ['beta', 'In beta'], ['released', 'Rilasciate'], ['cleanup', 'Da pulire'],
];
const KINDS = { feature: 'Feature', balance: 'Bilanciamento', bug: 'Bug', infra: 'Infrastruttura' };
const PRIORITY = { 1: 'Alta', 2: 'Media', 3: 'Bassa' };
let roadmap = []; // [{id, ...card}]

$('k-column').append(...COLUMNS.map(([key, label]) => el('option', { value: key }, label)));

async function loadRoadmap() {
  if (!isAdmin) return [];
  try {
    roadmap = (await getDocs(collection(db, 'roadmap'))).docs.map((row) => ({ id: row.id, ...row.data() }));
  } catch (error) {
    toast(`Roadmap: ${error.message}`);
    roadmap = [];
  }
  renderRoadmap();
  return roadmap;
}

function saveCard(card) {
  const { id, ...data } = card;
  data.updated = serverTimestamp();
  return setDoc(doc(db, 'roadmap', id), data);
}

function moveCard(card, column) {
  if (card.column === column) return Promise.resolve();
  return act(`${card.title} → ${COLUMNS.find(([key]) => key === column)[1]}`, () => saveCard({ ...card, column }).then(loadRoadmap));
}

function editCard(card) {
  $('k-title').textContent = card ? 'Modifica card' : 'Nuova card';
  $('k-id').value = card?.id || '';
  $('k-name').value = card?.title || '';
  $('k-desc').value = card?.description || '';
  $('k-kind').value = card?.kind || 'feature';
  $('k-priority').value = String(card?.priority || 2);
  $('k-column').value = card?.column || 'ideas';
  $('k-flag').value = card?.flag || '';
  $('k-target').value = card?.target || '';
  $('k-notes').value = card?.notes || '';
  if (card) $('k-form').scrollIntoView({ behavior: 'smooth' });
}

function renderRoadmap() {
  const board = $('k-board');
  board.replaceChildren(...COLUMNS.map(([key, label], index) => {
    const cards = roadmap.filter((card) => (card.column || 'ideas') === key)
      .sort((a, b) => (a.priority || 2) - (b.priority || 2) || String(a.title).localeCompare(String(b.title)));
    const column = el('div', { class: 'kcol', 'data-column': key },
      el('h3', {}, `${label} · ${cards.length}`),
      ...cards.map((card) => {
        const tags = [el('span', { class: `p${card.priority || 2}` }, PRIORITY[card.priority || 2]), el('span', {}, KINDS[card.kind] || card.kind || '')];
        if (card.flag) tags.push(el('span', {}, `flag ${card.flag}`));
        if (card.target) tags.push(el('span', {}, `v${card.target}`));
        const actions = [];
        if (index > 0) actions.push(el('button', { class: 'ghost', title: 'Colonna prima', onclick: () => moveCard(card, COLUMNS[index - 1][0]) }, '←'));
        if (index < COLUMNS.length - 1) actions.push(el('button', { class: 'ghost', title: 'Colonna dopo', onclick: () => moveCard(card, COLUMNS[index + 1][0]) }, '→'));
        actions.push(el('button', { class: 'ghost', onclick: () => editCard(card) }, 'Modifica'));
        if (key === 'dev' && card.flag && !features[card.flag]) {
          actions.push(el('button', {
            onclick: () => act(`Flag ${card.flag}`, () => setDoc(doc(db, 'features', card.flag), {
              description: card.title, canary: true, beta: false, release: false, created: serverTimestamp(),
            }).then(loadFeatures).then(renderRoadmap)),
          }, 'Crea flag'));
        }
        actions.push(el('button', { class: 'danger', onclick: () => confirm(`Eliminare "${card.title}"?`) && act('Elimina card', () => deleteDoc(doc(db, 'roadmap', card.id)).then(loadRoadmap)) }, '✕'));
        return el('div', {
          class: 'kcard', draggable: 'true',
          ondragstart: (event) => event.dataTransfer.setData('text/plain', card.id),
        }, el('b', {}, card.title), el('div', { class: 'tags' }, tags),
        card.description ? el('p', {}, card.description) : '', card.notes ? el('p', {}, `Note: ${card.notes}`) : '',
        el('div', { class: 'row' }, actions));
      }));
    column.addEventListener('dragover', (event) => { event.preventDefault(); column.classList.add('over'); });
    column.addEventListener('dragleave', () => column.classList.remove('over'));
    column.addEventListener('drop', (event) => {
      event.preventDefault();
      column.classList.remove('over');
      const card = roadmap.find((c) => c.id === event.dataTransfer.getData('text/plain'));
      if (card) moveCard(card, key);
    });
    return column;
  }));
}

$('k-form').addEventListener('submit', (event) => {
  event.preventDefault();
  const id = $('k-id').value || doc(collection(db, 'roadmap')).id;
  const old = roadmap.find((card) => card.id === id);
  const card = {
    id, title: $('k-name').value.trim(), description: $('k-desc').value.trim(), kind: $('k-kind').value,
    priority: Number($('k-priority').value), column: $('k-column').value, flag: $('k-flag').value.trim(),
    target: $('k-target').value.trim(), notes: $('k-notes').value.trim(), created: old?.created || serverTimestamp(),
  };
  act(old ? 'Card salvata' : 'Card creata', () => saveCard(card).then(() => { editCard(null); return loadRoadmap(); }));
});
$('k-cancel').addEventListener('click', () => editCard(null));

// The release a version belongs to: 2.7.8b1 -> 2.7.8
const releaseOf = (version) => String(version).replace(/((b|rc)\d+|\.dev\d+)$/, '');

// Cards follow their target version: a published beta of it -> In beta; its release at 100% -> Rilasciate
async function followVersions(published, rollout) {
  const moves = [];
  for (const card of roadmap) {
    if (!card.target) continue;
    const column = card.column || 'ideas';
    if (rollout?.release?.version === card.target && Number(rollout.release.percent) === 100) {
      if (!['released', 'cleanup'].includes(column)) moves.push({ ...card, column: 'released' });
    } else if (['approved', 'dev'].includes(column)
      && published.some((v) => channelOf(v) === 'beta' && releaseOf(v) === card.target)) {
      moves.push({ ...card, column: 'beta' });
    }
  }
  if (!moves.length) return;
  await Promise.all(moves.map(saveCard));
  toast(`Roadmap: ${moves.map((c) => c.title).join(', ')} spostate`);
  await loadRoadmap();
}

async function syncRoadmap() {
  if (!isAdmin) return;
  await loadRoadmap();
  try {
    const published = (await getDocs(collection(db, 'versions'))).docs
      .filter((row) => row.data().season !== undefined).map((row) => row.id);
    const release = await getDoc(doc(db, 'rollout', 'release'));
    await followVersions(published, { release: release.exists() ? release.data() : null });
  } catch (error) {
    toast(`Roadmap: ${error.message}`);
  }
}

// The version planner shows the cards aimed at that version, and turns on their flags
function renderPlanCards() {
  const version = $('v-version').value.trim();
  const box = $('v-cards');
  const cards = version ? roadmap.filter((card) => card.target && card.target === releaseOf(version)) : [];
  box.replaceChildren(...(cards.length ? [
    'Card della roadmap per questa versione: ',
    cards.map((card) => `${card.title}${card.flag ? ` (flag ${card.flag})` : ''}`).join(' · '),
  ] : []));
}

$('v-version').addEventListener('input', () => {
  renderPlanCards();
  const version = $('v-version').value.trim();
  for (const card of roadmap) {
    if (!card.flag || card.target !== releaseOf(version)) continue;
    const box = $('v-flags').querySelector(`input[name="${CSS.escape(card.flag)}"]`);
    if (box) box.checked = true;
  }
});

for (const button of document.querySelectorAll('#tabs button')) {
  button.addEventListener('click', () => {
    document.body.classList.toggle('on-roadmap', button.dataset.tab === 'roadmap');
    if (button.dataset.tab === 'roadmap') syncRoadmap();
    if (button.dataset.tab === 'versions') loadRoadmap().then(renderPlanCards);
  });
}
