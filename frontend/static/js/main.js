// ExamPilot Client Engine: Theme & Responsive Layout Management

document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  initSidebar();
  initAlerts();
});

function initTheme() {
  const toggleBtn = document.getElementById('themeToggleBtn');
  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-theme') || 'light';
      const target = current === 'dark' ? 'light' : 'dark';

      // Temporarily enable scoped smooth transition during manual toggle click
      document.documentElement.classList.add('theme-transitioning');
      document.documentElement.setAttribute('data-theme', target);

      try {
        localStorage.setItem('exampilot-theme', target);
      } catch (e) {}

      setTimeout(() => {
        document.documentElement.classList.remove('theme-transitioning');
      }, 300);
    });
  }
}

function initSidebar() {
  const sidebar = document.getElementById('appSidebar');
  const toggleBtn = document.getElementById('mobileSidebarToggle');
  const backdrop = document.getElementById('sidebarBackdrop');
  const mobileCloseBtn = document.getElementById('sidebarCloseMobileBtn');

  if (!sidebar) return;

  function setMobileSidebar(open) {
    if (open) {
      sidebar.classList.add('open');
      if (backdrop) backdrop.classList.add('active');
      document.body.classList.add('sidebar-mobile-open');
    } else {
      sidebar.classList.remove('open');
      if (backdrop) backdrop.classList.remove('active');
      document.body.classList.remove('sidebar-mobile-open');
    }
  }

  // Mobile toggle button click
  if (toggleBtn) {
    toggleBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      const willOpen = !sidebar.classList.contains('open');
      setMobileSidebar(willOpen);
    });
  }

  // Close mobile drawer on backdrop click
  if (backdrop) {
    backdrop.addEventListener('click', () => {
      setMobileSidebar(false);
    });
  }

  // Close mobile drawer on close button click
  if (mobileCloseBtn) {
    mobileCloseBtn.addEventListener('click', () => {
      setMobileSidebar(false);
    });
  }

  // Close mobile drawer when clicking navigation links on mobile
  const navLinks = sidebar.querySelectorAll('.nav-link-item');
  navLinks.forEach(link => {
    link.addEventListener('click', () => {
      if (window.innerWidth <= 768 && sidebar.classList.contains('open')) {
        setMobileSidebar(false);
      }
    });
  });

  // Close mobile drawer on Escape key
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && window.innerWidth <= 768 && sidebar.classList.contains('open')) {
      setMobileSidebar(false);
      if (toggleBtn) toggleBtn.focus();
    }
  });

  // Automatically reset mobile state if resized to desktop
  let resizeTimer;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (window.innerWidth > 768 && sidebar.classList.contains('open')) {
        setMobileSidebar(false);
      }
    }, 100);
  });
}

function initAlerts() {
  const alerts = document.querySelectorAll('.alert');
  alerts.forEach(alert => {
    setTimeout(() => {
      alert.style.transition = 'opacity 0.35s ease, max-height 0.35s ease, margin 0.35s ease, padding 0.35s ease';
      alert.style.overflow = 'hidden';
      alert.style.maxHeight = alert.scrollHeight + 'px';

      requestAnimationFrame(() => {
        alert.style.opacity = '0';
        alert.style.maxHeight = '0';
        alert.style.paddingTop = '0';
        alert.style.paddingBottom = '0';
        alert.style.marginTop = '0';
        alert.style.marginBottom = '0';
      });

      setTimeout(() => {
        if (alert.parentNode) {
          alert.remove();
        }
      }, 360);
    }, 5000);
  });
}
