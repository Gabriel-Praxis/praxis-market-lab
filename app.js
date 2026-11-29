/* All displayed performance comes from the saved campaign. No live prices or orders. */
(() => {
  'use strict';
  const data = window.LAB_DATA;
  const $ = (id) => document.getElementById(id);
  const resultRows = data.results.map((values) => Object.fromEntries(data.fields.map((key, i) => [key, values[i]])));
  const labels = {
    cash: 'Cash proxy', buy_hold_95: 'Buy & hold · dividends to cash',
    buy_hold_reinvest: 'Buy & hold · dividends reinvested', constant_50: 'Static 50% equity / 50% cash',
    sma_200: '200-day trend', trend_ensemble: 'Trend ensemble', vol_only: 'Volatility sizing only',
    ensemble_vol: 'Trend + volatility', ensemble_vol_band: 'Trend + volatility + trade band',
    adaptive: 'Adaptive learner', equal_mixture: 'Fixed equal mixture'
  };
  const periods = {
    SPY: [['later_evaluation', '2018–2025 · later evaluation'], ['development', '1994–2009 · development'],
      ['validation', '2010–2017 · validation'], ['recent_reserved', '2026 Jan–Sep · used evaluation'],
      ['full', '1994–2026 · full history']],
    QQQ: [['cross_asset', '2004–2025 · cross-asset check']],
    IWM: [['cross_asset', '2004–2025 · cross-asset check']]
  };
  const colors = { buy_hold_reinvest: '#3e769b', constant_50: '#a17c30', sma_200: '#507c6d',
    equal_mixture: '#7c8790', adaptive: '#98526e' };
  const chartKeys = Object.keys(colors);
  let selected = [];
  let eventsVisible = 5;
  const money = (value) => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value);
  const pct = (value, digits = 2) => Number.isFinite(value) ? `${(value * 100).toFixed(digits)}%` : '—';
  const readableDate = (date) => new Intl.DateTimeFormat('en-US', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(`${date}T12:00:00Z`));
  const escape = (value) => String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char]));

  function setPeriods() {
    $('period').replaceChildren(...periods[$('asset').value].map(([value, text]) => {
      const option = document.createElement('option'); option.value = value; option.textContent = text; return option;
    }));
  }
  function updateResults() {
    const asset = $('asset').value; const window = $('period').value;
    selected = resultRows.filter((row) => row.asset === asset && row.window === window &&
      row.cash_mode === $('cash').value && row.cost_bps === Number($('cost').value) && row.signal_lag === Number($('lag').value));
    const rows = [...selected];
    if ($('sort').value === 'cagr') rows.sort((a, b) => b.cagr - a.cagr);
    if ($('sort').value === 'drawdown') rows.sort((a, b) => b.max_close_drawdown - a.max_close_drawdown);
    if (!rows.length) { $('results-body').textContent = 'No saved results for this scenario.'; return; }
    const short = (Date.parse(rows[0].end) - Date.parse(rows[0].start)) / 86400000 < 365;
    $('return-heading').textContent = short ? 'Total return' : 'Annualized return';
    $('results-body').replaceChildren(...rows.map((row) => {
      const tr = document.createElement('tr');
      if (row.strategy === 'adaptive') tr.className = 'is-adaptive';
      if (['equal_mixture', 'constant_50'].includes(row.strategy)) tr.className = 'is-control';
      const total = row.final_value / 10000 - 1;
      [labels[row.strategy], short ? `${pct(total)} total` : pct(row.cagr), pct(row.max_close_drawdown),
        money(row.final_value), pct(row.average_close_equity_weight, 1), String(row.trade_count)]
        .forEach((text) => { const td = document.createElement('td'); td.textContent = text; tr.appendChild(td); });
      return tr;
    }));
    $('comparison-count').textContent = `${rows.length} strategies & controls`;
    $('scenario-caption').textContent = `${asset} · ${readableDate(rows[0].start)}–${readableDate(rows[0].end)} · ` +
      `${$('cost').value} bps one way · ${$('lag').value}-session signal age` +
      ($('cash').value === 'lagged_monthly_rf' ? ' · post hoc cash-precision sensitivity' : '') +
      (short ? ' · short interval: total returns shown' : '');
    drawChart();
  }
  function drawChart() {
    const chart = $('equity-chart');
    const base = $('cash').value === 'rf' && $('cost').value === '10' && $('lag').value === '1';
    $('curve-legend').hidden = !base;
    if (!base) {
      chart.setAttribute('aria-label', 'Equity history is not available for this saved scenario. Its metrics are shown in the table.');
      chart.innerHTML = '<p class="chart-unavailable">The saved equity-history plots use the base case: daily Treasury-bill proxy, 10 bps costs and 1-session signals. The table below shows the actual metrics for your selected scenario.</p>';
      $('history-note').textContent = 'No base-case history is substituted for a different selected scenario.';
      return;
    }
    const snapshot = data.curves[`${$('asset').value}_${$('period').value}`];
    const width = Math.max(300, chart.clientWidth); const height = width < 600 ? 270 : 330;
    const margin = { left: 58, right: 18, top: 18, bottom: 38 };
    const innerWidth = width - margin.left - margin.right; const innerHeight = height - margin.top - margin.bottom;
    const values = chartKeys.flatMap((key) => snapshot.series[key]);
    const minimum = Math.floor(Math.min(10000, ...values) / 1000) * 1000;
    const maximum = Math.ceil(Math.max(...values) / 1000) * 1000;
    const domain = Math.max(1000, maximum - minimum);
    const x = (index) => margin.left + index / (snapshot.dates.length - 1) * innerWidth;
    const y = (value) => margin.top + innerHeight - (value - minimum) / domain * innerHeight;
    const markup = [`<svg viewBox="0 0 ${width} ${height}" role="img" aria-labelledby="chart-title chart-description"><title id="chart-title">${escape($('asset').value)} simulated account values</title><desc id="chart-description">Weekly observations for five strategies. Exact daily metrics appear in the table below. This is historical simulation, not actual account performance.</desc>`];
    for (let tick = 0; tick <= 4; tick += 1) {
      const value = minimum + tick / 4 * domain; const top = y(value);
      markup.push(`<line x1="${margin.left}" y1="${top}" x2="${width - margin.right}" y2="${top}" stroke="#dce2e5" stroke-width="1"/><text x="${margin.left - 9}" y="${top + 4}" text-anchor="end" fill="#63717b" font-size="12">$${Math.round(value / 1000)}k</text>`);
    }
    const ticks = width < 600 ? 3 : 5;
    for (let tick = 0; tick < ticks; tick += 1) {
      const index = Math.round(tick / (ticks - 1) * (snapshot.dates.length - 1));
      markup.push(`<text x="${x(index)}" y="${height - 10}" text-anchor="middle" fill="#63717b" font-size="12">${snapshot.dates[index].slice(0, 7)}</text>`);
    }
    chartKeys.forEach((key) => {
      const path = snapshot.series[key].map((value, i) => `${i ? 'L' : 'M'}${x(i).toFixed(2)},${y(value).toFixed(2)}`).join(' ');
      markup.push(`<path d="${path}" fill="none" stroke="${colors[key]}" stroke-width="${key === 'adaptive' ? 2.5 : 1.8}" stroke-linejoin="round"/>`);
    });
    markup.push('</svg>'); chart.innerHTML = markup.join('');
    chart.setAttribute('aria-label', `${$('asset').value} historical simulated account values from ${snapshot.dates[0]} to ${snapshot.dates.at(-1)}`);
    $('history-note').textContent = 'Weekly history snapshot; daily-close records determine the table metrics. Initial capital $10,000. Dividends, cash and execution follow the report conventions.';
  }
  function updateNews() {
    const row = data.newsSummary.find((entry) => entry.ticker === 'ALL' && entry.horizon_sessions === $('news-horizon').value);
    const cells = [[pct(Number(row.mean_market_adjusted), 3), 'Mean stock return minus SPY'],
      [pct(Number(row.mean_less_illustrative_20bps), 3), 'Mean less illustrative 20 bps'],
      [pct(Number(row.positive_fraction), 1), 'Windows that outperformed SPY']];
    $('news-stats').replaceChildren(...cells.map(([value, label]) => {
      const item = document.createElement('div'); item.className = 'news-stat';
      const strong = document.createElement('strong'); strong.textContent = value;
      const span = document.createElement('span'); span.textContent = label; item.append(strong, span); return item;
    }));
  }
  function updateEvents() {
    const issuer = $('news-issuer').value;
    const records = data.newsEvents.filter((event) => issuer === 'ALL' || event.ticker === issuer).sort((a, b) => b.filing_date.localeCompare(a.filing_date));
    $('event-list').replaceChildren(...records.slice(0, eventsVisible).map((event) => {
      const item = document.createElement('li');
      const issuerLabel = document.createElement('span'); issuerLabel.className = 'issuer'; issuerLabel.textContent = event.ticker;
      const title = document.createElement('span'); title.className = 'event-date'; title.textContent = readableDate(event.filing_date);
      const kind = document.createElement('span'); kind.className = 'event-kind'; kind.textContent = 'Form 8-K · Item 2.02'; title.appendChild(kind);
      const link = document.createElement('a'); link.textContent = 'SEC original'; link.href = event.source_url;
      link.setAttribute('aria-label', `${event.ticker} SEC original filing from ${event.filing_date}`);
      item.append(issuerLabel, title, link); return item;
    }));
    $('more-events').hidden = eventsVisible >= records.length;
    $('more-events').textContent = `Show more records (${Math.min(eventsVisible, records.length)} of ${records.length})`;
  }
  function updateLearning() {
    const decision = data.learning[Number($('learning-month').value)];
    const expertLabels = { cash: 'Cash', sma_200: '200-day trend', trend_ensemble: 'Trend ensemble', vol_only: 'Volatility sizing' };
    $('learning-weights').replaceChildren(...Object.entries(decision.expert_weights).map(([expert, weight]) => {
      const row = document.createElement('div'); row.className = 'weight-row';
      const label = document.createElement('span'); label.textContent = expertLabels[expert];
      const track = document.createElement('div'); track.className = 'weight-track';
      const fill = document.createElement('div'); fill.className = 'weight-fill'; fill.style.width = `${weight * 100}%`; track.appendChild(fill);
      const value = document.createElement('span'); value.className = 'weight-number'; value.textContent = pct(weight, 1);
      row.append(label, track, value); return row;
    }));
    $('learning-caption').textContent = `SPY 2018–2025 replay · decision ${readableDate(decision.date)}. ` +
      `Target equity exposure ${pct(decision.target_equity_weight, 1)}. ` +
      (decision.last_feedback_period ? `Last completed feedback month: ${decision.last_feedback_period}.` : 'Initial equal weights; no completed feedback consumed yet.');
  }
  function exportCSV() {
    const fields = data.fields;
    const csv = [fields.join(','), ...selected.map((row) => fields.map((field) => row[field] ?? '').join(','))].join('\r\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
    const link = document.createElement('a'); link.href = url;
    link.download = `${$('asset').value}_${$('period').value}_${$('cash').value}_${$('cost').value}bps_lag${$('lag').value}.csv`;
    document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
  }
  $('curve-legend').innerHTML = chartKeys.map((key) => `<span><i style="--series:${colors[key]}" aria-hidden="true"></i>${escape(labels[key])}</span>`).join('');
  $('learning-month').replaceChildren(...data.learning.map((decision, index) => {
    const option = document.createElement('option'); option.value = String(index); option.textContent = readableDate(decision.date); return option;
  }));
  $('learning-month').value = String(data.learning.length - 1);
  setPeriods(); updateResults(); updateNews(); updateEvents(); updateLearning();
  $('scenario-form').addEventListener('submit', (event) => event.preventDefault());
  $('asset').addEventListener('change', () => { setPeriods(); updateResults(); });
  ['period', 'cash', 'cost', 'lag', 'sort'].forEach((id) => $(id).addEventListener('change', updateResults));
  $('news-horizon').addEventListener('change', updateNews);
  $('news-issuer').addEventListener('change', () => { eventsVisible = 5; updateEvents(); });
  $('more-events').addEventListener('click', () => { eventsVisible += 10; updateEvents(); });
  $('learning-month').addEventListener('change', updateLearning);
  $('export-csv').addEventListener('click', exportCSV);
  $('menu-toggle').addEventListener('click', () => {
    const open = $('main-nav').classList.toggle('is-open'); $('menu-toggle').setAttribute('aria-expanded', String(open));
  });
  $('main-nav').addEventListener('click', (event) => {
    if (event.target.closest('a')) { $('main-nav').classList.remove('is-open'); $('menu-toggle').setAttribute('aria-expanded', 'false'); }
  });
  let resizeTimer;
  window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(drawChart, 120); });
})();
