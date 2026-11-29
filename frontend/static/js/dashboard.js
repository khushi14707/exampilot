// ExamPilot Dashboard Visualization Engine
// Uses genuine metrics only; zero fabricated mock graphs

let dashboardRadarInstance = null;
let currentDashboardRadarData = null;

document.addEventListener('DOMContentLoaded', () => {
  initDashboardMasteryChart();
});

function initDashboardMasteryChart() {
  const radarCanvas = document.getElementById('masteryRadarChart');
  const radarContainer = document.getElementById('radarContainer');
  if (!radarCanvas || !radarContainer || typeof Chart === 'undefined') return;

  // Use preloaded server-side data immediately to avoid fetch delay and disk cache issues
  if (window.DASHBOARD_INITIAL_RADAR_DATA) {
    applyRadarData(window.DASHBOARD_INITIAL_RADAR_DATA, radarCanvas, radarContainer);
  } else {
    fetch('/api/dashboard/metrics')
      .then(res => res.json())
      .then(data => {
        applyRadarData(data.radar_data, radarCanvas, radarContainer);
      })
      .catch(err => {
        console.error("Failed to load dashboard metrics:", err);
      });
  }

  // Handle theme switch
  const themeToggle = document.getElementById('themeToggleBtn');
  if (themeToggle) {
    themeToggle.addEventListener('click', () => {
      setTimeout(() => {
        if (currentDashboardRadarData) {
          renderDashboardChart(radarCanvas, radarContainer, currentDashboardRadarData);
        }
      }, 50);
    });
  }

  // Handle window resize with debouncing
  let resizeTimer;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (dashboardRadarInstance) {
        dashboardRadarInstance.resize();
      }
    }, 150);
  });
}

function applyRadarData(radarData, canvas, container) {
  if (!radarData || !radarData.labels || radarData.labels.length === 0 || !radarData.has_data) {
    showChartEmptyState('radarContainer', 'Mastery Radar will activate once you enroll subjects or assess syllabus topics.');
    return;
  }
  currentDashboardRadarData = radarData;
  renderDashboardChart(canvas, container, radarData);
}

function renderDashboardChart(canvas, container, radarData) {
  if (dashboardRadarInstance) {
    dashboardRadarInstance.destroy();
    dashboardRadarInstance = null;
  }

  const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
  const textColor = isDark ? '#E2E8F0' : '#334155';
  const gridColor = isDark ? 'rgba(255, 255, 255, 0.12)' : 'rgba(0, 0, 0, 0.08)';
  const angleLineColor = isDark ? 'rgba(255, 255, 255, 0.14)' : 'rgba(0, 0, 0, 0.1)';
  const tickColor = isDark ? '#94A3B8' : '#64748B';
  const isSmall = window.innerWidth <= 768;

  const count = radarData.labels.length;

  // If at least 3 points, render as a rich, full Radar Chart
  if (count >= 3) {
    dashboardRadarInstance = new Chart(canvas, {
      type: 'radar',
      data: {
        labels: radarData.labels,
        datasets: [{
          label: 'Mastery Score %',
          data: radarData.scores,
          backgroundColor: isDark ? 'rgba(99, 102, 241, 0.28)' : 'rgba(99, 102, 241, 0.22)',
          borderColor: isDark ? 'rgba(129, 140, 248, 1)' : 'rgba(79, 70, 229, 1)',
          borderWidth: 2.5,
          pointBackgroundColor: isDark ? 'rgba(129, 140, 248, 1)' : 'rgba(79, 70, 229, 1)',
          pointBorderColor: '#ffffff',
          pointBorderWidth: 2,
          pointRadius: isSmall ? 4 : 5.5,
          pointHoverRadius: 7.5,
          pointHoverBackgroundColor: '#ffffff',
          pointHoverBorderColor: 'rgba(99, 102, 241, 1)',
          pointHoverBorderWidth: 2.5
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 350 },
        layout: {
          padding: {
            top: 20,
            bottom: 20,
            left: isSmall ? 12 : 28,
            right: isSmall ? 12 : 28
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: isDark ? '#1E293B' : '#0F172A',
            titleColor: '#FFFFFF',
            bodyColor: '#E2E8F0',
            titleFont: { size: 13, weight: '600' },
            bodyFont: { size: 12 },
            padding: 10,
            cornerRadius: 8,
            displayColors: false,
            callbacks: {
              label: function(context) {
                return `Calculated Mastery: ${context.raw}%`;
              }
            }
          }
        },
        scales: {
          r: {
            beginAtZero: true,
            min: 0,
            max: 100,
            ticks: {
              stepSize: 20,
              backdropColor: 'transparent',
              color: tickColor,
              font: { size: isSmall ? 9 : 11, weight: '500' }
            },
            grid: { color: gridColor, lineWidth: 1 },
            angleLines: { color: angleLineColor, lineWidth: 1 },
            pointLabels: {
              color: textColor,
              font: {
                size: isSmall ? 11 : 13,
                weight: '600',
                family: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif"
              },
              padding: isSmall ? 8 : 14,
              callback: function(label) {
                if (typeof label === 'string' && label.length > 22) {
                  const words = label.split(' ');
                  const lines = [];
                  let cur = '';
                  words.forEach(w => {
                    if ((cur + ' ' + w).trim().length > 20) {
                      if (cur) lines.push(cur.trim());
                      cur = w;
                    } else {
                      cur += (cur ? ' ' : '') + w;
                    }
                  });
                  if (cur) lines.push(cur.trim());
                  return lines;
                }
                return label;
              }
            }
          }
        }
      }
    });
  } else {
    // 1 or 2 data points: Render as clean Horizontal Bar Chart to avoid single-line radar collapse
    dashboardRadarInstance = new Chart(canvas, {
      type: 'bar',
      data: {
        labels: radarData.labels,
        datasets: [{
          label: 'Mastery Score %',
          data: radarData.scores,
          backgroundColor: isDark ? 'rgba(99, 102, 241, 0.45)' : 'rgba(99, 102, 241, 0.35)',
          borderColor: isDark ? 'rgba(129, 140, 248, 1)' : 'rgba(79, 70, 229, 1)',
          borderWidth: 1.5,
          borderRadius: 8,
          barThickness: isSmall ? 24 : 32,
          maxBarThickness: 40
        }]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        layout: {
          padding: {
            top: 15,
            bottom: 15,
            left: 10,
            right: 20
          }
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: isDark ? '#1E293B' : '#0F172A',
            titleColor: '#FFFFFF',
            bodyColor: '#E2E8F0',
            titleFont: { size: 13, weight: '600' },
            bodyFont: { size: 12 },
            padding: 10,
            cornerRadius: 8,
            displayColors: false,
            callbacks: {
              label: function(context) {
                return `Calculated Mastery: ${context.raw}%`;
              }
            }
          }
        },
        scales: {
          x: {
            beginAtZero: true,
            min: 0,
            max: 100,
            ticks: {
              stepSize: 20,
              color: tickColor,
              font: { size: 11 },
              callback: function(val) { return val + '%'; }
            },
            grid: { color: gridColor }
          },
          y: {
            ticks: {
              color: textColor,
              font: { weight: '600', size: 12 },
              callback: function(val, index) {
                const label = this.getLabelForValue(val);
                if (typeof label === 'string' && label.length > 28) {
                  return label.substring(0, 26) + '...';
                }
                return label;
              }
            },
            grid: { display: false }
          }
        }
      }
    });
  }
}

function showChartEmptyState(containerId, message) {
  const container = document.getElementById(containerId);
  if (container) {
    container.innerHTML = `
      <div style="padding: 2.5rem 1rem; text-align: center; color: var(--text-muted); width: 100%; height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center;">
        <svg style="width: 42px; height: 42px; margin: 0 auto 0.75rem; display: block; opacity: 0.6;" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
        </svg>
        <p style="font-size: 0.85rem; max-width: 320px; margin: 0 auto;">${message}</p>
      </div>
    `;
  }
}
