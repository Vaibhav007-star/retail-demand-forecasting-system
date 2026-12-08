import { initDemand3D } from '/static/js/demand3d.js';

const themeToggle = document.getElementById('themeToggle');
themeToggle.addEventListener('click', () => {
  const html = document.documentElement;
  const next = html.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  html.setAttribute('data-theme', next);
  themeToggle.textContent = next === 'dark' ? '☀ Light' : '🌙 Dark';
});

let view3d = null;

async function runForecast() {
  const payload = {
    store: Number(document.getElementById('inStore').value),
    week_of_year: Number(document.getElementById('inWeek').value),
    is_holiday: Number(document.getElementById('inHoliday').value),
    temperature: Number(document.getElementById('inTemp').value),
    lead_time_days: Number(document.getElementById('inLead').value),
    service_level_z: Number(document.getElementById('inServiceZ').value),
  };

  const res = await fetch('/api/forecast', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  document.getElementById('kpiWeekly').textContent = `$${Math.round(data.forecast_weekly_demand).toLocaleString()}`;
  document.getElementById('kpiDaily').textContent = `Daily: $${Math.round(data.daily_demand).toLocaleString()} · Band: $${Math.round(data.band_low).toLocaleString()}–$${Math.round(data.band_high).toLocaleString()}`;
  document.getElementById('kpiReorder').textContent = `$${Math.round(data.reorder_point).toLocaleString()}`;
  document.getElementById('kpiSafety').textContent = `Safety stock: $${Math.round(data.safety_stock).toLocaleString()}`;

  if (view3d) {
    view3d.updateBeacon(data.store, data.month, data.forecast_weekly_demand);
  }
}

document.getElementById('forecastForm').addEventListener('submit', (e) => {
  e.preventDefault();
  runForecast();
});

async function bootstrap() {
  const metrics = await (await fetch('/api/metrics')).json();

  view3d = initDemand3D({
    canvas: document.getElementById('demand3dCanvas'),
    fallback: document.getElementById('demand3dFallback'),
    surfacePoints: metrics.surface_3d,
  });

  new Chart(document.getElementById('seriesChart'), {
    type: 'line',
    data: {
      labels: metrics.forecast_series.map((s) => s.date),
      datasets: [
        {
          label: 'Actual Total Sales ($)',
          data: metrics.forecast_series.map((s) => s.actual),
          borderColor: '#0ea5e9',
          backgroundColor: 'rgba(14, 165, 233, 0.14)',
          tension: 0.25,
        },
        {
          label: 'Forecasted Sales ($)',
          data: metrics.forecast_series.map((s) => s.predicted),
          borderColor: '#10b981',
          borderDash: [5, 4],
          tension: 0.25,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { labels: { color: '#90a2ba' } } },
      scales: {
        x: { ticks: { color: '#90a2ba', maxTicksLimit: 8 }, grid: { display: false } },
        y: { ticks: { color: '#90a2ba' }, grid: { color: 'rgba(255,255,255,0.07)' } },
      },
    },
  });

  new Chart(document.getElementById('benchChart'), {
    type: 'bar',
    data: {
      labels: metrics.benchmarks.map((b) => b.model),
      datasets: [
        {
          label: 'Held-Out MAPE (%) — Lower is Better',
          data: metrics.benchmarks.map((b) => b.mape_pct),
          backgroundColor: ['rgba(245, 158, 11, 0.72)', 'rgba(16, 185, 129, 0.78)'],
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { labels: { color: '#90a2ba' } } },
      scales: {
        x: { ticks: { color: '#90a2ba' }, grid: { display: false } },
        y: { ticks: { color: '#90a2ba' }, grid: { color: 'rgba(255,255,255,0.07)' } },
      },
    },
  });

  await runForecast();
}

bootstrap();
