// BVB: starts the leaderboards' verifier when a game is waiting (docs/online.md).
//
// A Cloudflare Worker (free plan) with a Cron Trigger, every 2 minutes: it asks Firestore
// whether a submission is pending (the rules allow exactly that query, nothing more) and, if
// one is, starts the GitHub workflow online.yml (action verify), unless one is already
// queued or running. The workflow replays the games and updates the leaderboards in about
// a minute, then stops.
//
// Secret of the Worker (Settings > Variables and Secrets): GITHUB_TOKEN, a fine-grained
// GitHub token for this repository only, with "Actions: Read and write".
// Opening the Worker's URL only says whether a game is waiting (it starts nothing).
//
// The admin site (web/) asks it, at POST /admin/dispatch, to start the workflows Rollout
// (rollout.yml: percent, give to all, revert) and Release (release.yml: publish a planned
// beta or release). The request carries the admin's Firebase ID token: the Worker reads
// admins/<uid> from Firestore with that token (the rules let a user read only their own
// admins document, and Firestore checks the token), so only an admin gets through. Only those
// two workflows, with checked inputs.

const PROJECT = 'birds-vs-bats';
const API_KEY = 'AIzaSyAmAn2UPtoFXJMniP9d68juw-OC4KmGHmE'; // the game's public web key
const REPO = 'Onheiron/PY-birds-vs-bats';
const WORKFLOW = 'online.yml';

async function pending() {
  const query = {
    structuredQuery: {
      from: [{ collectionId: 'submissions' }],
      where: { fieldFilter: { field: { fieldPath: 'status' }, op: 'EQUAL', value: { stringValue: 'pending' } } },
      limit: 1,
    },
  };
  const url = `https://firestore.googleapis.com/v1/projects/${PROJECT}/databases/(default)/documents:runQuery?key=${API_KEY}`;
  const reply = await fetch(url, { method: 'POST', body: JSON.stringify(query) });
  if (!reply.ok) throw new Error(`Firestore ${reply.status}: ${await reply.text()}`);
  const rows = await reply.json();
  return rows.some((row) => row.document);
}

async function github(env, method, path, body) {
  const reply = await fetch(`https://api.github.com/repos/${REPO}${path}`, {
    method,
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: 'application/vnd.github+json',
      'User-Agent': 'bvb-verifier-worker',
      'X-GitHub-Api-Version': '2022-11-28',
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!reply.ok) throw new Error(`GitHub ${reply.status}: ${await reply.text()}`);
  return reply.status === 204 ? null : reply.json();
}

async function busy(env) {
  for (const status of ['queued', 'in_progress']) {
    const runs = await github(env, 'GET', `/actions/workflows/${WORKFLOW}/runs?status=${status}&per_page=1`);
    if (runs.total_count > 0) return true;
  }
  return false;
}

async function check(env) {
  if (!(await pending())) return 'no game waiting';
  if (await busy(env)) return 'a game is waiting: the verifier is already on it';
  await github(env, 'POST', `/actions/workflows/${WORKFLOW}/dispatches`, { ref: 'main', inputs: { action: 'verify' } });
  return 'a game is waiting: verifier started';
}

const SITE = 'https://onheiron.github.io'; // the admin site (GitHub Pages)
const CORS = {
  'Access-Control-Allow-Origin': SITE,
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Authorization, Content-Type',
};
const RELEASED = /^\d+\.\d+\.\d+$/;
const BETA = /^\d+\.\d+\.\d+(b|rc)\d+$/;

function reply(status, body) {
  return new Response(JSON.stringify(body), { status, headers: { ...CORS, 'Content-Type': 'application/json' } });
}

async function isAdmin(token) {
  let uid;
  try {
    let payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    payload += '='.repeat((4 - (payload.length % 4)) % 4);
    uid = JSON.parse(atob(payload)).user_id;
  } catch (error) {
    return false;
  }
  if (!uid || !/^[A-Za-z0-9]+$/.test(uid)) return false;
  // Firestore checks the token; the rules let a user read only their own admins document
  const url = `https://firestore.googleapis.com/v1/projects/${PROJECT}/databases/(default)/documents/admins/${uid}`;
  const answer = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
  return answer.ok;
}

function channelOf(version) {
  if (RELEASED.test(version)) return 'release';
  if (BETA.test(version)) return 'beta';
  return null;
}

// The workflow and inputs of an admin's request, or an error
function dispatchOf(body) {
  const inputs = body.inputs || {};
  const version = String(inputs.version || '').replace(/^v/, '');
  const percent = String(inputs.percent ?? '');
  if (!/^(100|[1-9]?[0-9])$/.test(percent)) return { error: 'percent: 0-100' };
  if (body.workflow === 'rollout') {
    const channel = String(inputs.channel || '');
    if (channelOf(version) !== channel) return { error: `${version} is not a ${channel} version` };
    const previous = String(inputs.previous || '').replace(/^v/, '');
    if (previous && channelOf(previous) !== channel) return { error: `previous ${previous} is not a ${channel} version` };
    return { workflow: 'rollout.yml', inputs: { channel, version, percent, previous } };
  }
  if (body.workflow === 'release') {
    if (!channelOf(version)) return { error: `${version}: only a beta or a release is published from the site` };
    return { workflow: 'release.yml', inputs: { version, publish: 'true', percent } };
  }
  return { error: 'workflow: rollout or release' };
}

async function admin(request, env) {
  if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS });
  if (request.method !== 'POST') return reply(405, { error: 'POST' });
  const token = (request.headers.get('Authorization') || '').replace(/^Bearer /, '');
  if (!token || !(await isAdmin(token))) return reply(403, { error: 'not an admin' });
  let body;
  try {
    body = await request.json();
  } catch (error) {
    return reply(400, { error: 'JSON body' });
  }
  const run = dispatchOf(body);
  if (run.error) return reply(400, run);
  await github(env, 'POST', `/actions/workflows/${run.workflow}/dispatches`, { ref: 'main', inputs: run.inputs });
  return reply(200, { started: run.workflow, inputs: run.inputs });
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(check(env).then(console.log));
  },
  async fetch(request, env) {
    if (new URL(request.url).pathname === '/admin/dispatch') {
      try {
        return await admin(request, env);
      } catch (error) {
        return reply(502, { error: String(error.message || error).slice(0, 300) });
      }
    }
    return new Response((await pending()) ? 'a game is waiting\n' : 'no game waiting\n');
  },
};
