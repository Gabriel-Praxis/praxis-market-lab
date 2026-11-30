'use strict';
const el = id => document.getElementById(id);
const write = (id, value) => { el(id).textContent = value; };
const date = value => value ? new Date(value).toLocaleString() : 'None yet';
let lastResponse = null;
function browserFailure() {
  write('connection-title', 'Dashboard unavailable');
  write('connection-detail', 'No current status can be verified. Any figures below are from the last response.');
  el('signal').className = 'signal bad';
  el('browser-warning').hidden = false;
  write('browser-warning', 'Check that the Windows computer is awake, the Python window is open, and Tailscale is connected on both devices.');
}
async function refresh() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch('/api/status', {cache: 'no-store', signal: controller.signal});
    if (!response.ok) throw new Error('Unavailable');
    const state = await response.json();
    if (!['paper', 'demo'].includes(state.mode) || state.orders_enabled !== false ||
        typeof state.broker_connected !== 'boolean') throw new Error('Invalid status');
    lastResponse = Date.now();
    const snapshot = state.snapshot;
    el('browser-warning').hidden = true;
    let title, detail, signal;
    if (state.mode === 'demo') {
      title = 'DEMO — no broker account connected'; signal = 'demo';
      detail = 'The zero counts are a test fixture. No paper API requests are being made.';
    } else if (state.error) {
      title = 'Paper connection check failed'; signal = 'bad';
      detail = state.diagnostic ? state.diagnostic.code + ': ' + state.diagnostic.message :
        'The last attempt failed. Displayed figures, if present, are retained from the last successful check.';
    } else if (state.stale || !state.broker_connected) {
      title = snapshot ? 'Paper evidence is stale' : 'Waiting for the first paper check'; signal = 'bad';
      detail = 'A fresh successful broker response is required before the account can be marked connected.';
    } else {
      title = 'Paper account connected — read-only'; signal = 'ok';
      detail = 'The last account, clock, position and open-order reads succeeded. Order submission is disabled.';
    }
    write('connection-title', title); write('connection-detail', detail);
    el('signal').className = 'signal ' + signal;
    write('account', snapshot?.account_status ?? '—');
    write('market', snapshot?.market_open === true ? 'Open' : snapshot?.market_open === false ? 'Closed' : '—');
    write('market-time', snapshot?.market_timestamp ? date(snapshot.market_timestamp) : 'Awaiting broker evidence');
    write('positions', snapshot?.position_count ?? '—');
    write('orders', snapshot?.open_order_count ?? '—');
    write('order-note', snapshot?.orders_may_be_truncated ? '500 returned; more may exist' : 'Read from the paper account');
    write('poll-interval', state.poll_interval_seconds + ' seconds');
    write('last-success', state.mode === 'demo' ? 'Demo fixture updated ' + date(state.last_success_at) : date(state.last_success_at));
    write('age', state.snapshot_age_seconds === null ? 'Unknown' : Math.round(state.snapshot_age_seconds) + ' seconds');
    write('browser-time', date(new Date(lastResponse).toISOString()));
  } catch (_error) { browserFailure(); }
  finally { clearTimeout(timeout); }
}
async function loop() { await refresh(); setTimeout(loop, 10000); }
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && (!lastResponse || Date.now() - lastResponse > 20000)) browserFailure();
});
loop();
