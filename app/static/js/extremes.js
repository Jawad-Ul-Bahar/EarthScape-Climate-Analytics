(function () {
  var dataset = null;
  var activeTab = 'rules';
  var citySel = document.getElementById('ext-city');
  var fromSel = document.getElementById('ext-year-from');
  var toSel = document.getElementById('ext-year-to');
  var typeSel = document.getElementById('ext-type');
  var typeWrap = document.getElementById('ext-type-wrap');
  var summaryEl = document.getElementById('ext-filter-summary');
  var resetBtn = document.getElementById('ext-reset-filters');
  var tabRules = document.getElementById('tab-rules');
  var tabMl = document.getElementById('tab-ml');
  var modeNote = document.getElementById('ext-mode-note');

  var UNIT_MAP = { 'C': 'degrees C', 'AQI': 'AQI', 'mm': 'mm', 'mm/hr': 'mm/h', 'km/h': 'km/h' };

  var rulesCtrl = null;
  var mlCtrl = null;

  function buildControllers() {
    rulesCtrl = UI.createTableController({
      tableId: 'extremes-table',
      colsBtnId: 'ext-cols-btn',
      colsMenuId: 'ext-cols-menu',
      rangeId: 'ext-range',
      pageInfoId: 'ext-page-info',
      pageSizeId: 'ext-page-size',
      firstBtnId: 'ext-first',
      prevBtnId: 'ext-prev',
      nextBtnId: 'ext-next',
      lastBtnId: 'ext-last',
      defaultSortKey: 'timestamp',
      defaultSortDir: 'desc',
      emptyHtml: 'No extreme events match the selected filters. Reset filters to view all events.',
      columns: [
        { key: 'timestamp', label: 'Timestamp', render: function (ev) { return '<span class="mono">' + ev.timestamp + '</span>'; } },
        { key: 'city', label: 'City' },
        { key: 'type', label: 'Type' },
        { key: 'value', label: 'Observed value', numeric: true, render: function (ev) { return UI.fmtMean(ev.value) + ' ' + (UNIT_MAP[ev.unit] || ev.unit); } },
        { key: 'threshold', label: 'Threshold', render: function (ev) { return '<span class="mono muted">' + ev.threshold + '</span>'; } },
        {
          key: 'severity',
          label: 'Severity',
          className: function (ev) { return 'status-' + (ev.severity || 'ok'); },
          render: function (ev) { return ev.severity === 'danger' ? 'High' : ev.severity === 'warn' ? 'Medium' : 'Low'; }
        }
      ]
    });

    mlCtrl = UI.createTableController({
      tableId: 'extremes-table',
      colsBtnId: 'ext-cols-btn',
      colsMenuId: 'ext-cols-menu',
      rangeId: 'ext-range',
      pageInfoId: 'ext-page-info',
      pageSizeId: 'ext-page-size',
      firstBtnId: 'ext-first',
      prevBtnId: 'ext-prev',
      nextBtnId: 'ext-next',
      lastBtnId: 'ext-last',
      defaultSortKey: 'score',
      defaultSortDir: 'asc',
      emptyHtml: 'No ML anomalies stored. Run: uv run python -m ml.retrain',
      columns: [
        { key: 'timestamp', label: 'Timestamp', render: function (r) { return '<span class="mono">' + r.timestamp + '</span>'; } },
        { key: 'city', label: 'City' },
        { key: 'score', label: 'Anomaly score', numeric: true, render: function (r) { return Number(r.score).toFixed(4); } },
        { key: 'Temperature_C', label: 'Temp (C)', numeric: true, render: function (r) { return UI.fmtMean(r.Temperature_C); } },
        { key: 'Humidity_Pct', label: 'Humidity (%)', numeric: true, render: function (r) { return UI.fmtMean(r.Humidity_Pct); } },
        { key: 'Wind_Speed_kmh', label: 'Wind (km/h)', numeric: true, render: function (r) { return UI.fmtMean(r.Wind_Speed_kmh); } },
        { key: 'AQI', label: 'AQI', numeric: true },
        { key: 'Condition', label: 'Condition' }
      ]
    });
  }

  function populateFilters(data) {
    data.meta.cities.forEach(function (c) {
      var opt = document.createElement('option');
      opt.value = c;
      opt.textContent = c;
      citySel.appendChild(opt);
    });
    for (var y = 2000; y <= 2019; y++) {
      var o1 = document.createElement('option');
      o1.value = String(y);
      o1.textContent = String(y);
      fromSel.appendChild(o1);

      var o2 = document.createElement('option');
      o2.value = String(y);
      o2.textContent = String(y);
      toSel.appendChild(o2);
    }

    var types = {};
    (data.extremes || []).forEach(function (ev) { types[ev.type] = true; });
    Object.keys(types).sort().forEach(function (t) {
      var opt = document.createElement('option');
      opt.value = t;
      opt.textContent = t;
      typeSel.appendChild(opt);
    });

    applyStateToInputs(UI.getFilters());
  }

  function applyStateToInputs(state) {
    citySel.value = state.city;
    fromSel.value = String(state.yearFrom);
    UI.syncYearDropdowns(fromSel, toSel, state.yearFrom, state.yearTo);
  }

  function render() {
    if (!dataset) return;
    var state = UI.getFilters();
    var typeVal = typeSel.value;
    summaryEl.textContent = UI.formatFilterSummary(state, activeTab === 'rules' ? (typeVal === 'all' ? 'all event types' : typeVal) : 'ML anomalies');
    resetBtn.classList.toggle('hidden', UI.isDefaultFilters(state, function () { return typeVal === 'all'; }));

    if (activeTab === 'rules') {
      typeWrap.classList.remove('hidden');
      modeNote.textContent = 'Rule-based threshold detections from MapReduce.';
      var rows = (dataset.extremes || []).filter(function (ev) {
        var evYear = parseInt(ev.timestamp.slice(0, 4), 10);
        return (state.city === 'all' || ev.city === state.city) &&
          evYear >= state.yearFrom && evYear <= state.yearTo &&
          (typeVal === 'all' || ev.type === typeVal);
      });
      rulesCtrl.setRows(rows, true);
    } else {
      typeWrap.classList.add('hidden');
      modeNote.textContent = 'IsolationForest per-city anomaly scores (lower score means more unusual).';
      var mlRows = (dataset.ml_anomalies || []).filter(function (r) {
        var yr = parseInt(String(r.timestamp).slice(0, 4), 10);
        return (state.city === 'all' || r.city === state.city) &&
          yr >= state.yearFrom && yr <= state.yearTo;
      });
      mlCtrl.setRows(mlRows, true);
    }
  }

  tabRules.addEventListener('click', function () {
    activeTab = 'rules';
    tabRules.classList.add('btn-primary');
    tabMl.classList.remove('btn-primary');
    render();
  });

  tabMl.addEventListener('click', function () {
    activeTab = 'ml';
    tabMl.classList.add('btn-primary');
    tabRules.classList.remove('btn-primary');
    render();
  });

  function handleFilterChange() {
    var yFrom = Number(fromSel.value);
    UI.syncYearDropdowns(fromSel, toSel, yFrom, toSel.value);
    UI.setFilters({ city: citySel.value, yearFrom: yFrom, yearTo: Number(toSel.value) });
    render();
  }

  citySel.addEventListener('change', handleFilterChange);
  fromSel.addEventListener('change', handleFilterChange);
  toSel.addEventListener('change', handleFilterChange);
  typeSel.addEventListener('change', render);

  resetBtn.addEventListener('click', function () {
    var def = UI.resetFilters();
    applyStateToInputs(def);
    typeSel.value = 'all';
    render();
    UI.notify('Filters reset to all cities, all types, and 2000 to 2018.');
  });

  buildControllers();
  function loadAndInit() {
    UI.showLoading();
    DataStore.load().then(function (data) {
      UI.clearStatus();
      dataset = data;
      if (citySel.options.length <= 1) populateFilters(data);
      render();
    }).catch(function (err) {
      UI.showError(err.message || 'Unable to load extreme events data.', loadAndInit);
    });
  }
  loadAndInit();
})();
