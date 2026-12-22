/* Chart.js Midnight Navy & Electric Cyan Theme Helpers */
const NGO_COLORS = {
  cyan: '#00E5FF',
  softCyan: '#67E8F9',
  blue: '#2563EB',
  sky: '#38BDF8',
  emerald: '#10B981',
  amber: '#FBBF24',
  rose: '#FB7185',
  indigo: '#818CF8',
  slate: '#94A3B8',
  grid: 'rgba(148, 163, 184, 0.12)',
  palette: ['#00E5FF', '#2563EB', '#10B981', '#FBBF24', '#FB7185', '#818CF8', '#38BDF8'],
};

if (typeof Chart !== 'undefined') {
  Chart.defaults.color = '#94A3B8';
  Chart.defaults.borderColor = NGO_COLORS.grid;
  Chart.defaults.font.family = "'Inter', sans-serif";
  Chart.defaults.font.size = 11.5;
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  Chart.defaults.plugins.legend.labels.boxWidth = 8;
}

function makeLineChart(id, labels, datasets, opts = {}) {
  const el = document.getElementById(id);
  if (!el || typeof Chart === 'undefined') return null;
  return new Chart(el, {
    type: 'line',
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: opts.legend !== false, position: 'top' },
        tooltip: {
          backgroundColor: 'rgba(11, 20, 38, 0.94)',
          borderColor: 'rgba(0, 229, 255, 0.35)',
          borderWidth: 1,
          titleColor: '#F8FAFC',
          bodyColor: '#CBD5E1',
          padding: 10,
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 30 } },
        y: { beginAtZero: opts.beginAtZero !== false, grid: { color: NGO_COLORS.grid } },
      },
    },
  });
}

function makeBarChart(id, labels, values, label = 'Value', horizontal = false, color = NGO_COLORS.cyan) {
  const el = document.getElementById(id);
  if (!el || typeof Chart === 'undefined') return null;
  return new Chart(el, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label,
        data: values,
        backgroundColor: Array.isArray(color) ? color : color + 'B8',
        borderColor: Array.isArray(color) ? color : color,
        borderWidth: 1,
        borderRadius: 6,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: horizontal ? 'y' : 'x',
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: horizontal ? NGO_COLORS.grid : 'transparent' }, beginAtZero: true },
        y: { grid: { color: horizontal ? 'transparent' : NGO_COLORS.grid }, beginAtZero: true },
      },
    },
  });
}

function makeDoughnutChart(id, labels, values) {
  const el = document.getElementById(id);
  if (!el || typeof Chart === 'undefined') return null;
  return new Chart(el, {
    type: 'doughnut',
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: NGO_COLORS.palette.slice(0, Math.max(labels.length, 1)),
        borderColor: '#0B1426',
        borderWidth: 2,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '66%',
      plugins: {
        legend: { position: 'bottom', labels: { padding: 12 } },
      },
    },
  });
}
