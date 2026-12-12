// Interactive App Logic for B2B Pune Market Analytics Dashboard.
// All figures come from the pipeline output data/processed/dashboard_data.csv
// (written by `python main.py`); nothing area-specific is hardcoded here.

const DATA_URL = '../data/processed/dashboard_data.csv';

// Columns kept as text; every other column is parsed as a number.
const TEXT_FIELDS = new Set([
  'area_id', 'district', 'taluka', 'area_name', 'opportunity_category',
  'primary_root_cause', 'root_cause_details', 'recommended_action', 'cluster_segment'
]);

const REQUIRED_FIELDS = [
  'area_id', 'taluka', 'area_name', 'opportunity_rank', 'opportunity_score', 'opportunity_category',
  'market_potential_score', 'current_penetration_rate', 'penetration_gap', 'total_sales',
  'total_transactions', 'active_customers', 'estimated_industrial_units', 'dealer_count',
  'avg_delivery_delay_days', 'avg_response_time_hours', 'service_delay_pct',
  'demand_gap_score', 'distribution_gap_score', 'service_gap_score',
  'primary_root_cause', 'root_cause_details', 'recommended_action', 'cluster_segment'
];

const CATEGORY_COLORS = {
  'High Opportunity': '#34d399',
  'Medium Opportunity': '#fbbf24',
  'Low Opportunity': '#f43f5e'
};

let areaData = [];
let matrixChart = null;
let selectedAreaId = null;

if (typeof document !== 'undefined') {
  document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('filter-category').addEventListener('change', applyFilters);
    document.getElementById('filter-gap').addEventListener('change', applyFilters);
    document.getElementById('csv-file-input').addEventListener('change', loadFromFilePicker);
    loadFromUrl();
  });
}

// ---------------------------------------------------------------------------
// Data loading
// ---------------------------------------------------------------------------

async function loadFromUrl() {
  try {
    const res = await fetch(DATA_URL, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status} while fetching ${DATA_URL}`);
    initDashboard(await res.text(), 'dashboard_data.csv');
  } catch (err) {
    // Opening index.html via file:// blocks fetch(); offer the manual file picker instead.
    showLoadNotice(err);
  }
}

async function loadFromFilePicker(event) {
  const file = event.target.files[0];
  if (!file) return;
  try {
    initDashboard(await file.text(), `${file.name} (uploaded)`);
  } catch (err) {
    showLoadNotice(err);
  }
}

function showLoadNotice(err) {
  document.getElementById('load-notice-reason').textContent = `Reason: ${err.message}`;
  document.getElementById('load-notice').hidden = false;
  document.getElementById('data-source').textContent = 'No data loaded';
}

// Minimal RFC 4180 parser: handles quoted fields, embedded commas, "" escapes, CRLF/LF.
function parseCSV(text) {
  text = text.replace(/^﻿/, '');
  const rows = [];
  let row = [];
  let field = '';
  let inQuotes = false;

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; }
        else inQuotes = false;
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      inQuotes = true;
    } else if (ch === ',') {
      row.push(field);
      field = '';
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text[i + 1] === '\n') i++;
      row.push(field);
      rows.push(row);
      row = [];
      field = '';
    } else {
      field += ch;
    }
  }
  if (field !== '' || row.length) {
    row.push(field);
    rows.push(row);
  }

  const nonEmpty = rows.filter((r) => !(r.length === 1 && r[0] === ''));
  if (nonEmpty.length < 2) throw new Error('CSV has no data rows.');
  const [header, ...body] = nonEmpty;
  return { header, records: body.map((r) => Object.fromEntries(header.map((h, j) => [h, r[j] ?? '']))) };
}

function toRecord(raw) {
  const rec = {};
  for (const [key, value] of Object.entries(raw)) {
    rec[key] = TEXT_FIELDS.has(key) ? value : Number(value);
  }
  return rec;
}

function initDashboard(csvText, sourceLabel) {
  const { header, records } = parseCSV(csvText);
  const missing = REQUIRED_FIELDS.filter((f) => !header.includes(f));
  if (missing.length) throw new Error(`CSV is missing columns: ${missing.join(', ')}. Re-run python main.py.`);

  areaData = records.map(toRecord).sort((a, b) => a.opportunity_rank - b.opportunity_rank);

  document.getElementById('load-notice').hidden = true;
  document.getElementById('data-source').textContent = `Data: ${sourceLabel} · ${areaData.length} areas`;

  renderKpis(areaData);
  populateGapFilter(areaData);
  applyFilters();

  // Focus the top-ranked untapped market, falling back to the #1 area.
  const focus = areaData.find((a) => a.cluster_segment === 'High Untapped Opportunity') || areaData[0];
  selectArea(focus.area_id);
}

// ---------------------------------------------------------------------------
// Rendering
// ---------------------------------------------------------------------------

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

const sum = (rows, key) => rows.reduce((acc, r) => acc + r[key], 0);
const fmtInt = (n) => Math.round(n).toLocaleString('en-IN');
const fmtCrore = (n) => `₹${(n / 1e7).toLocaleString('en-IN', { maximumFractionDigits: 1, minimumFractionDigits: 1 })} Cr`;

function renderKpis(data) {
  const totalUnits = sum(data, 'estimated_industrial_units');
  const totalCustomers = sum(data, 'active_customers');
  const penetration = totalUnits ? (totalCustomers / totalUnits) * 100 : 0;
  const highOpp = data.filter((a) => a.opportunity_category === 'High Opportunity');

  document.getElementById('kpi-sales').textContent = fmtCrore(sum(data, 'total_sales'));
  document.getElementById('kpi-sales-sub').textContent = `${fmtInt(sum(data, 'total_transactions'))} Transactions`;
  document.getElementById('kpi-units').textContent = fmtInt(totalUnits);
  document.getElementById('kpi-units-sub').textContent = `Across ${data.length} Pune Talukas`;
  document.getElementById('kpi-customers').textContent = fmtInt(totalCustomers);
  document.getElementById('kpi-penetration').textContent = `${penetration.toFixed(1)}%`;
  document.getElementById('kpi-penetration-sub').textContent = `${(100 - penetration).toFixed(1)}% Untapped Gap`;
  document.getElementById('kpi-high-opp').textContent = `${highOpp.length} Area${highOpp.length === 1 ? '' : 's'}`;
  document.getElementById('kpi-high-opp-sub').textContent = highOpp.length
    ? highOpp.map((a) => a.taluka).join(' & ')
    : 'None at score ≥ 75';
}

function populateGapFilter(data) {
  const select = document.getElementById('filter-gap');
  const current = select.value;
  const gaps = [...new Set(data.map((a) => a.primary_root_cause))].sort();
  select.innerHTML = '<option value="All">All Root Causes</option>' +
    gaps.map((g) => `<option value="${escapeHtml(g)}">${escapeHtml(g)}</option>`).join('');
  select.value = gaps.includes(current) ? current : 'All';
}

function applyFilters() {
  const catFilter = document.getElementById('filter-category').value;
  const gapFilter = document.getElementById('filter-gap').value;

  const filtered = areaData.filter((row) =>
    (catFilter === 'All' || row.opportunity_category === catFilter) &&
    (gapFilter === 'All' || row.primary_root_cause === gapFilter)
  );

  renderTable(filtered);
  renderChart(filtered);
}

function categoryClass(category) {
  if (category === 'High Opportunity') return 'status-high';
  if (category === 'Medium Opportunity') return 'status-medium';
  return 'status-low';
}

function renderTable(data) {
  const tbody = document.getElementById('table-body');
  tbody.innerHTML = '';

  if (!data.length) {
    tbody.innerHTML = '<tr class="empty-row"><td colspan="6">No areas match the selected filters.</td></tr>';
    return;
  }

  data.forEach((row) => {
    const tr = document.createElement('tr');
    tr.dataset.areaId = row.area_id;
    tr.tabIndex = 0;
    tr.classList.toggle('selected', row.area_id === selectedAreaId);
    tr.addEventListener('click', () => selectArea(row.area_id));
    tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') selectArea(row.area_id); });

    tr.innerHTML = `
      <td><strong>#${row.opportunity_rank}</strong></td>
      <td><strong>${escapeHtml(row.taluka)}</strong></td>
      <td><strong>${row.opportunity_score.toFixed(1)}</strong></td>
      <td><span class="status-badge ${categoryClass(row.opportunity_category)}">${escapeHtml(row.opportunity_category)}</span></td>
      <td>${row.current_penetration_rate.toFixed(1)}%</td>
      <td><span class="gap-badge">${escapeHtml(row.primary_root_cause)}</span></td>
    `;
    tbody.appendChild(tr);
  });
}

function metricRow(label, valueHtml, color) {
  const style = color ? ` style="color:${color};"` : '';
  return `
    <div class="detail-metric">
      <span style="color:var(--text-muted);">${label}</span>
      <strong${style}>${valueHtml}</strong>
    </div>`;
}

function selectArea(areaId) {
  const item = areaData.find((a) => a.area_id === areaId);
  if (!item) return;
  selectedAreaId = areaId;

  document.querySelectorAll('#table-body tr').forEach((tr) => {
    tr.classList.toggle('selected', tr.dataset.areaId === areaId);
  });

  document.getElementById('detail-selected-area').textContent = `${item.taluka} (${item.area_id})`;

  const severity = (v) => `${v.toFixed(0)} / 100`;
  document.getElementById('detail-content').innerHTML = `
    <div class="detail-box">
      ${metricRow('Industrial Hub Name:', escapeHtml(item.area_name))}
      ${metricRow('Opportunity Score & Tier:', `${item.opportunity_score.toFixed(1)} / 100 (${escapeHtml(item.opportunity_category)}) · Rank #${item.opportunity_rank}`, 'var(--accent-blue)')}
      ${metricRow('Market Potential Score:', `${item.market_potential_score.toFixed(1)} / 100`)}
      ${metricRow('Current Market Penetration:', `${item.current_penetration_rate.toFixed(1)}% (Gap: ${item.penetration_gap.toFixed(1)}%)`,
        item.current_penetration_rate < 10 ? 'var(--accent-rose)' : 'var(--accent-emerald)')}
      ${metricRow('Total Sales:', `${fmtCrore(item.total_sales)} · ${fmtInt(item.active_customers)} customers`)}
      ${metricRow('Active Dealer Network:', `${item.dealer_count} active dealer(s)`, item.dealer_count === 0 ? 'var(--accent-rose)' : null)}
      ${metricRow('Avg Delivery Delay:', `${item.avg_delivery_delay_days.toFixed(1)} days (${item.service_delay_pct.toFixed(1)}% of orders late)`,
        item.avg_delivery_delay_days > 2 ? 'var(--accent-rose)' : null)}
      ${metricRow('Avg Service Response Time:', `${item.avg_response_time_hours.toFixed(1)} hours`)}
      ${metricRow('Gap Severity (Demand / Distribution / Service):',
        `${severity(item.demand_gap_score)} · ${severity(item.distribution_gap_score)} · ${severity(item.service_gap_score)}`)}
      ${metricRow('Primary Root Cause:', escapeHtml(item.primary_root_cause), 'var(--accent-purple)')}
      ${metricRow('Scikit-Learn ML Segment:', escapeHtml(item.cluster_segment))}
    </div>
    <div class="recommendation-banner">
      <strong>Diagnosis:</strong> ${escapeHtml(item.root_cause_details)}<br><br>
      <strong>🎯 Strategic Business Recommendation:</strong><br>
      ${escapeHtml(item.recommended_action)}
    </div>
  `;
}

function renderChart(data) {
  const points = data.map((d) => ({
    x: d.market_potential_score,
    y: d.current_penetration_rate,
    label: d.taluka,
    score: d.opportunity_score,
    area_id: d.area_id
  }));
  const colors = data.map((d) => CATEGORY_COLORS[d.opportunity_category] || '#94a3b8');

  // Y-axis sized from all areas (not the filtered subset) so the scale stays stable.
  const maxPen = Math.max(...areaData.map((d) => d.current_penetration_rate), 0);
  const yMax = Math.max(10, Math.ceil(maxPen / 5) * 5 + 5);

  if (matrixChart) {
    matrixChart.data.datasets[0].data = points;
    matrixChart.data.datasets[0].backgroundColor = colors;
    matrixChart.options.scales.y.max = yMax;
    matrixChart.update();
    return;
  }

  const ctx = document.getElementById('matrixChart').getContext('2d');
  matrixChart = new Chart(ctx, {
    type: 'scatter',
    data: {
      datasets: [{
        label: 'Pune Industrial Areas',
        data: points,
        backgroundColor: colors,
        pointRadius: 10,
        pointHoverRadius: 14
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      onClick: (_evt, elements) => {
        if (elements.length) selectArea(matrixChart.data.datasets[0].data[elements[0].index].area_id);
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) => {
              const p = c.raw;
              return `${p.label}: Potential ${p.x.toFixed(1)}, Penetration ${p.y.toFixed(1)}% (Opp Score: ${p.score.toFixed(1)})`;
            }
          }
        }
      },
      scales: {
        x: {
          title: { display: true, text: 'Market Potential Score (0-100)', color: '#94a3b8' },
          grid: { color: 'rgba(255, 255, 255, 0.1)' },
          ticks: { color: '#94a3b8' },
          min: 0,
          max: 100
        },
        y: {
          title: { display: true, text: 'Current Penetration Rate (%)', color: '#94a3b8' },
          grid: { color: 'rgba(255, 255, 255, 0.1)' },
          ticks: { color: '#94a3b8' },
          min: 0,
          max: yMax
        }
      }
    }
  });
}

// Exposed for Node-based testing; no effect in the browser.
if (typeof module !== 'undefined') module.exports = { parseCSV, toRecord };
