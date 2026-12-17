/**
 * EduSense Staff Dashboard Visualizations & Interactive Filtering
 */

document.addEventListener('DOMContentLoaded', () => {
  initRiskChart();
  initMetricsChart();
  initDashboardTableFilter();
});

function initRiskChart() {
  const chartEl = document.getElementById('riskDoughnutChart');
  if (!chartEl || typeof Chart === 'undefined') return;

  const good = parseInt(chartEl.dataset.good || '0', 10);
  const warning = parseInt(chartEl.dataset.warning || '0', 10);
  const atRisk = parseInt(chartEl.dataset.atRisk || '0', 10);

  new Chart(chartEl, {
    type: 'doughnut',
    data: {
      labels: ['Good Standing', 'Warning Needed', 'Critical At-Risk'],
      datasets: [{
        data: [good, warning, atRisk],
        backgroundColor: [
          '#34C759', // Apple Green
          '#FF9500', // Apple Orange
          '#FF3B30'  // Apple Red
        ],
        borderWidth: 2,
        borderColor: '#FFFFFF',
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '72%',
      plugins: {
        legend: {
          position: 'bottom',
          labels: {
            usePointStyle: true,
            padding: 16,
            font: { family: "'Plus Jakarta Sans', -apple-system, sans-serif", size: 12, weight: 600 }
          }
        },
        tooltip: {
          backgroundColor: '#1D1D1F',
          padding: 12,
          cornerRadius: 10,
          titleFont: { family: "'Plus Jakarta Sans', sans-serif", size: 13, weight: 700 },
          bodyFont: { family: "'Plus Jakarta Sans', sans-serif", size: 12 }
        }
      }
    }
  });
}

function initMetricsChart() {
  const chartEl = document.getElementById('metricsBarChart');
  if (!chartEl || typeof Chart === 'undefined') return;

  const att = parseFloat(chartEl.dataset.att || '0');
  const marks = parseFloat(chartEl.dataset.marks || '0');
  const ass = parseFloat(chartEl.dataset.ass || '0');
  const internalPct = parseFloat(chartEl.dataset.internal || '0');

  new Chart(chartEl, {
    type: 'bar',
    data: {
      labels: ['Attendance (%)', 'Internal (%)', 'Avg Marks (/100)', 'Assignment (%)'],
      datasets: [{
        label: 'Cohort Average',
        data: [att, internalPct, marks, ass],
        backgroundColor: [
          'rgba(0, 122, 255, 0.85)',
          'rgba(14, 165, 233, 0.85)',
          'rgba(88, 86, 214, 0.85)',
          'rgba(52, 199, 89, 0.85)'
        ],
        borderRadius: 8,
        barThickness: 34
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        y: {
          beginAtZero: true,
          max: 100,
          grid: { color: 'rgba(0, 0, 0, 0.05)' },
          ticks: { font: { family: "'Plus Jakarta Sans', sans-serif", size: 11 } }
        },
        x: {
          grid: { display: false },
          ticks: { font: { family: "'Plus Jakarta Sans', sans-serif", size: 11, weight: 600 } }
        }
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#1D1D1F',
          padding: 12,
          cornerRadius: 10
        }
      }
    }
  });
}

function initDashboardTableFilter() {
  const searchInput = document.getElementById('dashTableSearch');
  const statusFilter = document.getElementById('dashStatusFilter');
  const table = document.getElementById('dashStudentsTable');
  if (!table) return;

  const tbody = document.getElementById('dashStudentsTbody') || table.querySelector('tbody');
  const rows = Array.from(tbody.querySelectorAll('.dash-student-row, tr[data-status]'));
  let sortField = 'id';
  let sortAscending = true;

  function filterAndSortRows() {
    const q = (searchInput ? searchInput.value : '').toLowerCase().trim();
    const st = (statusFilter ? statusFilter.value : 'ALL').toUpperCase();

    let visibleRows = [];

    rows.forEach(row => {
      const text = row.innerText.toLowerCase();
      const rowStatus = (row.getAttribute('data-status') || '').toUpperCase();

      const matchesSearch = !q || text.includes(q);
      const matchesStatus = (st === 'ALL') || rowStatus.includes(st) || (st === 'AT RISK' && rowStatus.includes('RISK')) || (st === 'GOOD' && rowStatus.includes('GOOD')) || (st === 'WARNING' && rowStatus.includes('WARNING'));

      if (matchesSearch && matchesStatus) {
        row.style.display = '';
        visibleRows.push(row);
      } else {
        row.style.display = 'none';
      }
    });

    // Sort visible rows
    visibleRows.sort((a, b) => {
      if (sortField === 'att' || sortField === 'marks' || sortField === 'risk' || sortField === 'internal') {
        const valA = parseFloat(a.getAttribute(`data-${sortField}`)) || 0;
        const valB = parseFloat(b.getAttribute(`data-${sortField}`)) || 0;
        return sortAscending ? valA - valB : valB - valA;
      } else {
        const valA = (a.getAttribute(`data-${sortField}`) || '').toLowerCase();
        const valB = (b.getAttribute(`data-${sortField}`) || '').toLowerCase();
        return sortAscending ? valA.localeCompare(valB, undefined, { numeric: true }) : valB.localeCompare(valA, undefined, { numeric: true });
      }
    });

    visibleRows.forEach(row => tbody.appendChild(row));

    // Update sort icons
    document.querySelectorAll('.dash-sortable-th').forEach(th => {
      const col = th.getAttribute('data-col');
      const icon = th.querySelector('.sort-icon');
      if (col === sortField) {
        th.style.color = 'var(--color-accent)';
        if (icon) icon.textContent = sortAscending ? '▲' : '▼';
      } else {
        th.style.color = '';
        if (icon) icon.textContent = '⇅';
      }
    });
  }

  if (searchInput) searchInput.addEventListener('input', filterAndSortRows);
  if (statusFilter) statusFilter.addEventListener('change', filterAndSortRows);

  document.querySelectorAll('.dash-sortable-th').forEach(th => {
    th.addEventListener('click', function () {
      const col = this.getAttribute('data-col');
      if (sortField === col) {
        sortAscending = !sortAscending;
      } else {
        sortField = col;
        sortAscending = true;
      }
      filterAndSortRows();
    });
  });
}

window.exportDashboardCsv = function() {
  const rows = Array.from(document.querySelectorAll('#dashStudentsTbody .dash-student-row'))
    .filter(r => r.style.display !== 'none');
  if (!rows.length) {
    if (window.showToast) window.showToast('No visible student rows to export.', 'warning');
    return;
  }
  const header = ['Student ID', 'Name', 'Department', 'Batch', 'Parent WhatsApp', 'Attendance %', 'Internal (/40)', 'Avg Marks', 'Risk Score', 'Status'];
  const lines = [header.join(',')];
  rows.forEach(r => {
    const cells = r.querySelectorAll('td');
    const vals = [
      r.getAttribute('data-id') || '',
      (cells[1]?.querySelector('div')?.textContent || '').trim(),
      (cells[2]?.textContent || '').trim(),
      r.getAttribute('data-batch') || '',
      r.getAttribute('data-parent') || '',
      r.getAttribute('data-att') || '0',
      r.getAttribute('data-internal') || '0',
      r.getAttribute('data-marks') || '0',
      r.getAttribute('data-risk') || '0',
      r.getAttribute('data-status') || ''
    ].map(v => `"${String(v).replace(/"/g, '""')}"`);
    lines.push(vals.join(','));
  });
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = 'edusense_cohort_summary.csv';
  link.click();
  if (window.showToast) window.showToast(`Exported ${rows.length} student records to CSV.`, 'success');
};
