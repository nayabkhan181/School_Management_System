document.addEventListener('DOMContentLoaded', function () {
  const sidebar = document.getElementById('dashboardSidebar');
  const mobileToggle = document.getElementById('sidebarToggle');
  const backdrop = document.getElementById('sidebarBackdrop');

  function closeMobileSidebar() {
    if (sidebar) sidebar.classList.remove('show');
    if (backdrop) backdrop.classList.remove('show');
    hideRichTooltip();
  }

  if (mobileToggle && sidebar) {
    mobileToggle.addEventListener('click', () => {
      sidebar.classList.toggle('show');
      if (backdrop) backdrop.classList.toggle('show');
    });
  }
  if (backdrop) {
    backdrop.addEventListener('click', closeMobileSidebar);
  }

  // Rich Sidebar Hover Tooltip (stays open while cursor is on icon or tooltip; tap on mobile)
  let tooltipEl = null;
  let hoverTimer = null;
  let hideTimer = null;

  function ensureTooltipEl() {
    if (!tooltipEl) {
      tooltipEl = document.createElement('div');
      tooltipEl.className = 'sidebar-rich-tooltip';
      tooltipEl.innerHTML = '<div class="sidebar-rich-tooltip-title"></div><div class="sidebar-rich-tooltip-desc"></div>';
      tooltipEl.addEventListener('mouseenter', () => {
        if (hideTimer) {
          clearTimeout(hideTimer);
          hideTimer = null;
        }
      });
      tooltipEl.addEventListener('mouseleave', () => {
        scheduleHideTooltip();
      });
      document.body.appendChild(tooltipEl);
    }
    return tooltipEl;
  }

  function hideRichTooltip() {
    if (hoverTimer) {
      clearTimeout(hoverTimer);
      hoverTimer = null;
    }
    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }
    if (tooltipEl) {
      tooltipEl.classList.remove('visible');
    }
  }

  function scheduleHideTooltip() {
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(() => {
      if (tooltipEl) tooltipEl.classList.remove('visible');
    }, 160);
  }

  function showRichTooltip(target) {
    const title = target.getAttribute('data-tooltip-title') || target.getAttribute('data-sidebar-tooltip');
    const desc = target.getAttribute('data-tooltip-desc') || '';
    if (!title) return;

    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }

    const tip = ensureTooltipEl();
    tip.querySelector('.sidebar-rich-tooltip-title').textContent = title;
    const descEl = tip.querySelector('.sidebar-rich-tooltip-desc');
    descEl.textContent = desc;
    descEl.style.display = desc ? 'block' : 'none';

    const rect = target.getBoundingClientRect();
    const sidebarRect = sidebar ? sidebar.getBoundingClientRect() : rect;
    const isMobile = window.innerWidth < 768;

    tip.classList.toggle('mobile-pos', isMobile);
    tip.style.visibility = 'hidden';
    tip.classList.add('visible');
    const tipRect = tip.getBoundingClientRect();

    let top = rect.top + rect.height / 2 - tipRect.height / 2;
    top = Math.max(10, Math.min(top, window.innerHeight - tipRect.height - 10));

    let left = isMobile ? 16 : sidebarRect.right + 10;
    if (left + tipRect.width > window.innerWidth - 10) {
      left = Math.max(10, window.innerWidth - tipRect.width - 10);
    }

    tip.style.top = `${top}px`;
    tip.style.left = `${left}px`;
    tip.style.visibility = 'visible';
  }

  if (sidebar) {
    sidebar.querySelectorAll('[data-tooltip-title], [data-sidebar-tooltip]').forEach((item) => {
      item.addEventListener('mouseenter', () => {
        if (hideTimer) clearTimeout(hideTimer);
        if (hoverTimer) clearTimeout(hoverTimer);
        hoverTimer = setTimeout(() => showRichTooltip(item), 150);
      });
      item.addEventListener('mouseleave', () => {
        if (hoverTimer) clearTimeout(hoverTimer);
        scheduleHideTooltip();
      });
      item.addEventListener('touchstart', () => {
        if (window.innerWidth < 768) {
          showRichTooltip(item);
          setTimeout(hideRichTooltip, 2200);
        }
      }, { passive: true });
    });

    const scrollContainer = sidebar.querySelector('.sidebar-nav-scroll');
    if (scrollContainer) {
      scrollContainer.addEventListener('scroll', hideRichTooltip);
    }
  }

  // Auto-show Bootstrap toasts
  document.querySelectorAll('.toast').forEach((el) => {
    const toast = new bootstrap.Toast(el, { delay: 4500 });
    toast.show();
  });

  // Live table search helper
  document.querySelectorAll('[data-table-search]').forEach((input) => {
    const targetSelector = input.getAttribute('data-table-search');
    const table = document.querySelector(targetSelector);
    if (!table) return;
    input.addEventListener('input', function () {
      const q = this.value.toLowerCase().trim();
      table.querySelectorAll('tbody tr').forEach((row) => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(q) ? '' : 'none';
      });
    });
  });

  // Confirm dialog for dangerous actions
  document.querySelectorAll('[data-confirm]').forEach((el) => {
    el.addEventListener('click', function (e) {
      const msg = this.getAttribute('data-confirm') || 'Are you sure you want to proceed?';
      if (!confirm(msg)) {
        e.preventDefault();
      }
    });
  });
});
