(function (global) {
  var FILTER_KEY = 'earthscape_filters';
  var DEFAULT_FILTERS = { city: 'all', yearFrom: 2000, yearTo: 2018 };
  var noticeTimer = null;

  function fmtMean(val) {
    return Number(val).toFixed(1);
  }

  function fmtCount(val) {
    return Math.round(Number(val)).toLocaleString();
  }

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  function getFilters() {
    try {
      var raw = sessionStorage.getItem(FILTER_KEY);
      if (!raw) return Object.assign({}, DEFAULT_FILTERS);
      var parsed = JSON.parse(raw);
      return {
        city: parsed.city || 'all',
        yearFrom: Number(parsed.yearFrom) || 2000,
        yearTo: Number(parsed.yearTo) || 2018
      };
    } catch (e) {
      return Object.assign({}, DEFAULT_FILTERS);
    }
  }

  function setFilters(patch) {
    var next = Object.assign(getFilters(), patch);
    if (next.yearTo < next.yearFrom) {
      next.yearTo = next.yearFrom;
    }
    sessionStorage.setItem(FILTER_KEY, JSON.stringify(next));
    return next;
  }

  function resetFilters() {
    var next = Object.assign({}, DEFAULT_FILTERS);
    sessionStorage.setItem(FILTER_KEY, JSON.stringify(next));
    return next;
  }

  function isDefaultFilters(state, extraDefault) {
    var base = state.city === DEFAULT_FILTERS.city &&
      state.yearFrom === DEFAULT_FILTERS.yearFrom &&
      state.yearTo === DEFAULT_FILTERS.yearTo;
    if (!base) return false;
    if (extraDefault) {
      return extraDefault();
    }
    return true;
  }

  function formatFilterSummary(state, extraText) {
    var cityText = state.city === 'all' ? 'All cities' : state.city;
    var text = 'Showing ' + cityText + ', ' + state.yearFrom + ' to ' + state.yearTo;
    if (extraText) text += ', ' + extraText;
    return text;
  }

  function syncYearDropdowns(fromSel, toSel, fromVal, toVal) {
    if (!fromSel || !toSel) return;
    Array.prototype.forEach.call(toSel.options, function (opt) {
      opt.disabled = Number(opt.value) < Number(fromVal);
    });
    if (Number(toVal) < Number(fromVal)) {
      toSel.value = String(fromVal);
    } else {
      toSel.value = String(toVal);
    }
  }

  function notify(message, options) {
    options = options || {};
    var box = document.getElementById('global-notice');
    if (!box) return;
    clearTimeout(noticeTimer);

    box.className = 'notice-bar';
    box.innerHTML = '';

    var msgSpan = document.createElement('span');
    msgSpan.textContent = message;
    box.appendChild(msgSpan);

    if (typeof options.onUndo === 'function') {
      var undoBtn = document.createElement('button');
      undoBtn.type = 'button';
      undoBtn.className = 'text-link-btn';
      undoBtn.textContent = 'Undo';
      undoBtn.addEventListener('click', function () {
        clearTimeout(noticeTimer);
        box.className = 'hidden';
        options.onUndo();
      });
      box.appendChild(undoBtn);
    }

    noticeTimer = setTimeout(function () {
      box.className = 'hidden';
      box.innerHTML = '';
    }, 4000);
  }

  function showLoading() {
    var el = document.getElementById('global-status');
    if (!el) return;
    el.className = 'loading-line';
    el.textContent = 'Loading data';
  }

  function clearStatus() {
    var el = document.getElementById('global-status');
    if (!el) return;
    el.className = 'hidden';
    el.textContent = '';
  }

  function showError(message, onRetry) {
    var el = document.getElementById('global-status');
    if (!el) return;
    el.className = 'error-line';
    el.innerHTML = '';
    var span = document.createElement('span');
    span.textContent = message || 'Unable to load sample data.';
    el.appendChild(span);
    if (typeof onRetry === 'function') {
      var retryBtn = document.createElement('button');
      retryBtn.type = 'button';
      retryBtn.className = 'text-link-btn';
      retryBtn.textContent = 'Retry';
      retryBtn.addEventListener('click', onRetry);
      el.appendChild(retryBtn);
    }
  }

  function setupChartPanel(panelId, chartId, tableId, aboutText) {
    var panel = document.getElementById(panelId);
    if (!panel) return { setTableHtml: function () {} };

    var aboutBtn = panel.querySelector('[data-action="about"]');
    var aboutBox = panel.querySelector('[data-role="about"]');
    var toggleBtn = panel.querySelector('[data-action="view-table"]');
    var chartEl = document.getElementById(chartId);
    var tableEl = document.getElementById(tableId);

    if (aboutBox && aboutText) {
      aboutBox.textContent = aboutText;
    }

    if (aboutBtn && aboutBox) {
      aboutBtn.addEventListener('click', function () {
        var hidden = aboutBox.classList.toggle('hidden');
        aboutBtn.textContent = hidden ? 'About this chart' : 'Hide note';
      });
    }

    if (toggleBtn && chartEl && tableEl) {
      toggleBtn.addEventListener('click', function () {
        var showingTable = !tableEl.classList.contains('hidden');
        if (showingTable) {
          tableEl.classList.add('hidden');
          chartEl.classList.remove('hidden');
          toggleBtn.textContent = 'View as table';
        } else {
          chartEl.classList.add('hidden');
          tableEl.classList.remove('hidden');
          toggleBtn.textContent = 'View as chart';
        }
      });
    }

    return {
      setTableHtml: function (html) {
        if (tableEl) tableEl.innerHTML = html;
      }
    };
  }

  function createTableController(config) {
    var state = {
      sortKey: config.defaultSortKey,
      sortDir: config.defaultSortDir || 'asc',
      page: 1,
      pageSize: config.pageSize || 15,
      hiddenCols: {}
    };

    var tableEl = document.getElementById(config.tableId);
    var thead = tableEl.querySelector('thead');
    var tbody = tableEl.querySelector('tbody');
    var colsBtn = document.getElementById(config.colsBtnId);
    var colsMenu = document.getElementById(config.colsMenuId);
    var rangeEl = document.getElementById(config.rangeId);
    var pageInfoEl = document.getElementById(config.pageInfoId);
    var pageSizeSel = document.getElementById(config.pageSizeId);
    var firstBtn = document.getElementById(config.firstBtnId);
    var prevBtn = document.getElementById(config.prevBtnId);
    var nextBtn = document.getElementById(config.nextBtnId);
    var lastBtn = document.getElementById(config.lastBtnId);

    var currentRows = [];

    function renderColumnsMenu() {
      if (!colsMenu) return;
      colsMenu.innerHTML = config.columns.map(function (col) {
        var checked = !state.hiddenCols[col.key] ? 'checked' : '';
        return '<label><input type="checkbox" data-col="' + col.key + '" ' + checked + '> ' + col.label + '</label>';
      }).join('');

      colsMenu.querySelectorAll('input[data-col]').forEach(function (cb) {
        cb.addEventListener('change', function () {
          var key = cb.getAttribute('data-col');
          var visibleCount = config.columns.filter(function (c) { return !state.hiddenCols[c.key]; }).length;
          if (!cb.checked && visibleCount <= 1) {
            cb.checked = true;
            return;
          }
          state.hiddenCols[key] = !cb.checked;
          render();
        });
      });
    }

    if (colsBtn && colsMenu) {
      colsBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        colsMenu.classList.toggle('hidden');
      });
      document.addEventListener('click', function (e) {
        if (!colsMenu.contains(e.target) && e.target !== colsBtn) {
          colsMenu.classList.add('hidden');
        }
      });
      renderColumnsMenu();
    }

    if (pageSizeSel) {
      pageSizeSel.addEventListener('change', function () {
        state.pageSize = Number(pageSizeSel.value) || 15;
        state.page = 1;
        render();
      });
    }

    if (firstBtn) firstBtn.addEventListener('click', function () { state.page = 1; render(); });
    if (prevBtn) prevBtn.addEventListener('click', function () { if (state.page > 1) { state.page--; render(); } });
    if (nextBtn) nextBtn.addEventListener('click', function () {
      var tp = Math.max(1, Math.ceil(currentRows.length / state.pageSize));
      if (state.page < tp) { state.page++; render(); }
    });
    if (lastBtn) lastBtn.addEventListener('click', function () {
      state.page = Math.max(1, Math.ceil(currentRows.length / state.pageSize));
      render();
    });

    function getSortedRows() {
      var rows = currentRows.slice();
      if (!state.sortKey) return rows;
      rows.sort(function (a, b) {
        var va = a[state.sortKey];
        var vb = b[state.sortKey];
        var cmp = typeof va === 'string' ? va.localeCompare(vb) : Number(va) - Number(vb);
        return state.sortDir === 'asc' ? cmp : -cmp;
      });
      return rows;
    }

    function render() {
      var visibleCols = config.columns.filter(function (c) { return !state.hiddenCols[c.key]; });

      thead.innerHTML = '<tr>' + visibleCols.map(function (c) {
        var cls = (c.numeric ? 'num ' : '') + 'sortable';
        var arrow = '';
        if (state.sortKey === c.key) {
          arrow = state.sortDir === 'asc' ? ' \u2191' : ' \u2193';
        }
        return '<th class="' + cls + '" data-key="' + c.key + '" tabindex="0">' + c.label + arrow + '</th>';
      }).join('') + '</tr>';

      thead.querySelectorAll('th.sortable').forEach(function (th) {
        function toggleSort() {
          var key = th.getAttribute('data-key');
          if (state.sortKey === key) {
            state.sortDir = state.sortDir === 'asc' ? 'desc' : 'asc';
          } else {
            state.sortKey = key;
            state.sortDir = 'asc';
          }
          state.page = 1;
          render();
        }
        th.addEventListener('click', toggleSort);
        th.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            toggleSort();
          }
        });
      });

      var sorted = getSortedRows();
      var total = sorted.length;
      var totalPages = Math.max(1, Math.ceil(total / state.pageSize));
      if (state.page > totalPages) state.page = totalPages;

      var startIdx = (state.page - 1) * state.pageSize;
      var slice = sorted.slice(startIdx, startIdx + state.pageSize);

      if (slice.length === 0) {
        tbody.innerHTML = '<tr><td colspan="' + visibleCols.length + '" class="muted" style="text-align:center; padding:20px;">' +
          (config.emptyHtml || 'No matching rows.') + '</td></tr>';
      } else {
        tbody.innerHTML = slice.map(function (row) {
          return '<tr>' + visibleCols.map(function (c) {
            var cls = c.numeric ? 'num' : (c.className ? c.className(row) : '');
            var val = c.render ? c.render(row) : row[c.key];
            return '<td class="' + cls + '">' + val + '</td>';
          }).join('') + '</tr>';
        }).join('');
      }

      if (rangeEl) {
        if (total === 0) {
          rangeEl.textContent = 'Rows 0 of 0';
        } else {
          rangeEl.textContent = 'Rows ' + (startIdx + 1) + ' to ' + (startIdx + slice.length) + ' of ' + total.toLocaleString();
        }
      }
      if (pageInfoEl) pageInfoEl.textContent = state.page + ' / ' + totalPages;
      if (firstBtn) firstBtn.disabled = state.page <= 1;
      if (prevBtn) prevBtn.disabled = state.page <= 1;
      if (nextBtn) nextBtn.disabled = state.page >= totalPages;
      if (lastBtn) lastBtn.disabled = state.page >= totalPages;
    }

    return {
      setRows: function (rows, resetPage) {
        currentRows = rows;
        if (resetPage) state.page = 1;
        render();
      },
      getRows: getSortedRows
    };
  }

  global.UI = {
    fmtMean: fmtMean,
    fmtCount: fmtCount,
    csrfToken: csrfToken,
    getFilters: getFilters,
    setFilters: setFilters,
    resetFilters: resetFilters,
    isDefaultFilters: isDefaultFilters,
    formatFilterSummary: formatFilterSummary,
    syncYearDropdowns: syncYearDropdowns,
    notify: notify,
    showLoading: showLoading,
    clearStatus: clearStatus,
    showError: showError,
    setupChartPanel: setupChartPanel,
    createTableController: createTableController
  };
})(window);
