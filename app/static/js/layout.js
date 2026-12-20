(function () {
  var PAGES = [
    { name: 'Overview', url: '/', group: 'Monitor' },
    { name: 'Data table', url: '/explorer', group: 'Monitor' },
    { name: 'Extreme events', url: '/extremes', group: 'Monitor' },
    { name: 'Live feed', url: '/live', group: 'Monitor' },
    { name: 'Relationships', url: '/analysis', group: 'Analyze' },
    { name: 'Trend forecast', url: '/forecast', group: 'Analyze' },
    { name: 'Alerts', url: '/alerts', group: 'Manage' },
    { name: 'Support', url: '/support', group: 'Manage' },
    { name: 'Profile', url: '/profile', group: 'Account' },
    { name: 'Users', url: '/admin/users', group: 'Admin', adminOnly: true },
    { name: 'System', url: '/admin/system', group: 'Admin', adminOnly: true }
  ];

  var CITIES = [
    'Lahore', 'Faisalabad', 'Multan', 'Islamabad', 'Quetta',
    'Peshawar', 'Sialkot', 'Hyderabad', 'Karachi', 'Rawalpindi'
  ];

  var themeBtn = document.getElementById('theme-toggle');
  var menuBtn = document.getElementById('menu-toggle');
  var sidebar = document.getElementById('sidebar');
  var isAdmin = (document.body.getAttribute('data-role') || '').toLowerCase() === 'admin';

  function updateThemeLabel() {
    if (!themeBtn) return;
    var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    themeBtn.textContent = isDark ? 'Light theme' : 'Dark theme';
  }

  updateThemeLabel();

  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      var next = isDark ? 'light' : 'dark';
      if (next === 'dark') {
        document.documentElement.setAttribute('data-theme', 'dark');
      } else {
        document.documentElement.removeAttribute('data-theme');
      }
      localStorage.setItem('earthscape_theme', next);
      updateThemeLabel();
      window.dispatchEvent(new CustomEvent('earthscape:themechange'));
    });
  }

  if (menuBtn && sidebar) {
    menuBtn.addEventListener('click', function () {
      sidebar.classList.toggle('open');
    });
  }

  var helpStrip = document.getElementById('first-use-help');
  var dismissHelp = document.getElementById('dismiss-help');
  if (helpStrip && localStorage.getItem('earthscape_help_dismissed') !== '1') {
    helpStrip.classList.remove('hidden');
  }
  if (dismissHelp && helpStrip) {
    dismissHelp.addEventListener('click', function () {
      localStorage.setItem('earthscape_help_dismissed', '1');
      helpStrip.classList.add('hidden');
    });
  }

  var glossaryDrawer = document.getElementById('glossary-drawer');
  var glossaryOpen = document.getElementById('glossary-open');
  var glossaryClose = document.getElementById('glossary-close');

  function setGlossary(open) {
    if (!glossaryDrawer) return;
    glossaryDrawer.classList.toggle('open', open);
    glossaryDrawer.setAttribute('aria-hidden', open ? 'false' : 'true');
    if (open && glossaryClose) glossaryClose.focus();
  }

  if (glossaryOpen) glossaryOpen.addEventListener('click', function () { setGlossary(true); });
  if (glossaryClose) glossaryClose.addEventListener('click', function () { setGlossary(false); });

  var searchInput = document.getElementById('sidebar-search');
  var searchResults = document.getElementById('sidebar-search-results');

  function renderSearch(query) {
    if (!searchResults) return;
    var q = query.trim().toLowerCase();
    if (!q) {
      searchResults.classList.add('hidden');
      searchResults.innerHTML = '';
      return;
    }

    var matches = [];

    PAGES.forEach(function (p) {
      if (p.adminOnly && !isAdmin) return;
      if (p.name.toLowerCase().indexOf(q) !== -1) {
        matches.push({ label: p.name, type: p.group, action: 'page', url: p.url });
      }
    });

    CITIES.forEach(function (c) {
      if (c.toLowerCase().indexOf(q) !== -1) {
        matches.push({ label: c, type: 'City', action: 'city', city: c });
      }
    });

    if (matches.length === 0) {
      searchResults.innerHTML = '<div class="search-result-item muted">No matching pages or cities.</div>';
      searchResults.classList.remove('hidden');
      return;
    }

    searchResults.innerHTML = matches.slice(0, 8).map(function (m, idx) {
      return '<button type="button" class="search-result-item" data-idx="' + idx + '">' +
        '<span>' + m.label + '</span>' +
        '<span class="muted" style="font-size:11px;">' + m.type + '</span>' +
        '</button>';
    }).join('');
    searchResults.classList.remove('hidden');

    searchResults.querySelectorAll('button[data-idx]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var item = matches[parseInt(btn.getAttribute('data-idx'), 10)];
        if (item.action === 'page') {
          window.location.href = item.url;
        } else {
          var current = { city: item.city, yearFrom: 2000, yearTo: 2018 };
          try {
            var saved = JSON.parse(sessionStorage.getItem('earthscape_filters') || 'null');
            if (saved) current = Object.assign(saved, { city: item.city });
          } catch (e) {}
          sessionStorage.setItem('earthscape_filters', JSON.stringify(current));
          window.location.href = '/';
        }
      });
    });
  }

  if (searchInput) {
    searchInput.addEventListener('input', function () {
      renderSearch(searchInput.value);
    });
  }

  document.addEventListener('keydown', function (e) {
    if (e.key === '/' && document.activeElement &&
        ['INPUT', 'TEXTAREA', 'SELECT'].indexOf(document.activeElement.tagName) === -1) {
      e.preventDefault();
      if (searchInput) searchInput.focus();
    } else if (e.key === 'Escape') {
      setGlossary(false);
      if (searchResults) searchResults.classList.add('hidden');
      if (sidebar) sidebar.classList.remove('open');
    }
  });

  document.addEventListener('click', function (e) {
    if (searchResults && searchInput && !searchResults.contains(e.target) && e.target !== searchInput) {
      searchResults.classList.add('hidden');
    }
  });
})();
