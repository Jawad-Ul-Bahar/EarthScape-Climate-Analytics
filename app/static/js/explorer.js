(function () {
  var dataset = null;
  var citySel = document.getElementById('exp-city');
  var fromSel = document.getElementById('exp-year-from');
  var toSel = document.getElementById('exp-year-to');
  var summaryEl = document.getElementById('exp-filter-summary');
  var resetBtn = document.getElementById('exp-reset-filters');
  var exportNote = document.getElementById('exp-export-note');

  var tableCtrl = UI.createTableController({
    tableId: 'explorer-table',
    colsBtnId: 'exp-cols-btn',
    colsMenuId: 'exp-cols-menu',
    rangeId: 'exp-range',
    pageInfoId: 'exp-page-info',
    pageSizeId: 'exp-page-size',
    firstBtnId: 'exp-first',
    prevBtnId: 'exp-prev',
    nextBtnId: 'exp-next',
    lastBtnId: 'exp-last',
    defaultSortKey: 'year',
    defaultSortDir: 'asc',
    emptyHtml: 'No station records match this filter. Reset filters to view all rows.',
    columns: [
      { key: 'city', label: 'City' },
      { key: 'year', label: 'Year', numeric: true },
      { key: 'mean_temp', label: 'Mean temp (degrees C)', numeric: true, render: function (r) { return UI.fmtMean(r.mean_temp); } },
      { key: 'mean_humidity', label: 'Humidity (percent)', numeric: true, render: function (r) { return UI.fmtMean(r.mean_humidity); } },
      { key: 'mean_aqi', label: 'Mean AQI', numeric: true, render: function (r) { return UI.fmtMean(r.mean_aqi); } },
      { key: 'max_wind', label: 'Max wind (km/h)', numeric: true, render: function (r) { return UI.fmtMean(r.max_wind); } },
      { key: 'total_precip', label: 'Precipitation (mm)', numeric: true, render: function (r) { return UI.fmtMean(r.total_precip); } }
    ]
  });

  function populateFilters(data) {
    data.meta.cities.forEach(function (c) {
      var opt = document.createElement('option');
      opt.value = c;
      opt.textContent = c;
      citySel.appendChild(opt);
    });
    for (var y = 2000; y <= 2018; y++) {
      var o1 = document.createElement('option');
      o1.value = String(y);
      o1.textContent = String(y);
      fromSel.appendChild(o1);

      var o2 = document.createElement('option');
      o2.value = String(y);
      o2.textContent = String(y);
      toSel.appendChild(o2);
    }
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
    summaryEl.textContent = UI.formatFilterSummary(state);
    resetBtn.classList.toggle('hidden', UI.isDefaultFilters(state));

    var rows = dataset.yearly.filter(function (r) {
      return (state.city === 'all' || r.city === state.city) &&
        r.year >= state.yearFrom && r.year <= state.yearTo;
    });

    tableCtrl.setRows(rows, true);
    exportNote.textContent = 'Exports the ' + UI.fmtCount(rows.length) + ' filtered rows';
  }

  function handleFilterChange() {
    var yFrom = Number(fromSel.value);
    UI.syncYearDropdowns(fromSel, toSel, yFrom, toSel.value);
    UI.setFilters({
      city: citySel.value,
      yearFrom: yFrom,
      yearTo: Number(toSel.value)
    });
    render();
  }

  citySel.addEventListener('change', handleFilterChange);
  fromSel.addEventListener('change', handleFilterChange);
  toSel.addEventListener('change', handleFilterChange);

  resetBtn.addEventListener('click', function () {
    var def = UI.resetFilters();
    applyStateToInputs(def);
    render();
    UI.notify('Filters reset to all cities and 2000 to 2018.');
  });

  document.getElementById('exp-export').addEventListener('click', function () {
    var rows = tableCtrl.getRows();
    if (rows.length === 0) {
      UI.notify('No rows to export for the current filter.');
      return;
    }
    var header = ['City', 'Year', 'Mean_Temp_C', 'Mean_Humidity_Pct', 'Mean_AQI', 'Max_Wind_kmh', 'Total_Precip_mm'];
    var lines = [header.join(',')];
    rows.forEach(function (r) {
      lines.push([r.city, r.year, r.mean_temp, r.mean_humidity, r.mean_aqi, r.max_wind, r.total_precip].join(','));
    });
    var blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'earthscape_climate_export.csv';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    UI.notify('Exported ' + UI.fmtCount(rows.length) + ' rows to CSV.');
  });

  function loadAndInit() {
    UI.showLoading();
    DataStore.load().then(function (data) {
      UI.clearStatus();
      dataset = data;
      if (citySel.options.length <= 1) populateFilters(data);
      render();
    }).catch(function () {
      UI.showError('Unable to load climate sample data.', loadAndInit);
    });
  }

  loadAndInit();
})();
