/* NGO Intelligence — UI interactivity, collapsible sidebar, global search */
document.addEventListener('DOMContentLoaded', () => {
  // Collapsible Sidebar (Mobile / Tablet)
  const sidebar = document.getElementById('appSidebar');
  const backdrop = document.getElementById('sidebarBackdrop');
  const toggleBtn = document.getElementById('sidebarToggleBtn');

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove('open');
    if (backdrop) backdrop.classList.remove('show');
  }
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener('click', () => {
      sidebar.classList.toggle('open');
      if (backdrop) backdrop.classList.toggle('show');
    });
  }
  if (backdrop) backdrop.addEventListener('click', closeSidebar);

  // Global live search
  const searchInput = document.getElementById('globalSearchInput');
  const searchResults = document.getElementById('globalSearchResults');
  let timer = null;
  if (searchInput && searchResults) {
    searchInput.addEventListener('input', () => {
      clearTimeout(timer);
      const q = searchInput.value.trim();
      if (q.length < 2) {
        searchResults.classList.remove('show');
        searchResults.innerHTML = '';
        return;
      }
      timer = setTimeout(async () => {
        try {
          const res = await fetch(`/global-search?q=${encodeURIComponent(q)}`);
          if (!res.ok) return;
          const data = await res.json();
          if (!data.results || data.results.length === 0) {
            searchResults.innerHTML = '<div class="px-3 py-2 text-muted-glass small">No matching records found.</div>';
          } else {
            searchResults.innerHTML = data.results.map(r =>
              `<a href="${r.url}"><span>${r.label}</span><span class="badge-glass badge-cyan">${r.type}</span></a>`
            ).join('');
          }
          searchResults.classList.add('show');
        } catch (err) {
          console.error('Search error:', err);
        }
      }, 220);
    });

    document.addEventListener('click', (e) => {
      if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
        searchResults.classList.remove('show');
      }
    });
  }

  // Confirm delete prompts
  document.querySelectorAll('[data-confirm]').forEach(el => {
    el.addEventListener('submit', (e) => {
      const msg = el.getAttribute('data-confirm') || 'Are you sure?';
      if (!window.confirm(msg)) e.preventDefault();
    });
  });
});
