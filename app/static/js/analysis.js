(function () {
  var CORR_METRICS = [
    { key: 'Temperature_C', yearlyKey: 'mean_temp', label: 'Temp (degrees C)' },
    { key: 'Humidity_Pct', yearlyKey: 'mean_humidity', label: 'Humidity (percent)' },
    { key: 'Pressure_hPa', yearlyKey: 'mean_pressure', label: 'Pressure (hPa)' },
    { key: 'Wind_Speed_kmh', yearlyKey: 'max_wind', label: 'Wind (km/h)' },
    { key: 'Precipitation_mm', yearlyKey: 'total_precip', label: 'Precip (mm)' },
    { key: 'AQI', yearlyKey: 'mean_aqi', label: 'AQI' }
  ];

  var dataset = null;
  var citySel = document.getElementById('an-city');
  var fromSel = document.getElementById('an-year-from');
  var toSel = document.getElementById('an-year-to');
  var xSel = document.getElementById('sc-x');
  var ySel = document.getElementById('sc-y');
  var summaryEl = document.getElementById('an-filter-summary');
  var resetBtn = document.getElementById('an-reset-filters');
  var topPairsEl = document.getElementById('corr-top-pairs');

  var scatterPanel = UI.setupChartPanel(
    'panel-scatter',
    'chart-scatter',
    'table-scatter',
    'Each point is one city-year observation. Tighter diagonal clustering indicates a stronger linear relationship.'
  );

  function metricByYearlyKey(key) {
    return CORR_METRICS.filter(function (m) { return m.yearlyKey === key; })[0];
  }

  function corrShade(r) {
    var absR = Math.abs(r);
    if (absR < 0.15) return 'heat-1';
    if (absR < 0.35) return 'heat-2';
    if (absR < 0.55) return 'heat-3';
    if (absR < 0.75) return 'heat-4';
    return 'heat-5';
  }

  function populateControls(data) {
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

    CORR_METRICS.forEach(function (m) {
      var o1 = document.createElement('option');
      o1.value = m.yearlyKey;
      o1.textContent = m.label;
      xSel.appendChild(o1);

      var o2 = document.createElement('option');
      o2.value = m.yearlyKey;
      o2.textContent = m.label;
      ySel.appendChild(o2);
    });
    xSel.value = 'mean_temp';
    ySel.value = 'mean_humidity';
    applyStateToInputs(UI.getFilters());
  }

  function applyStateToInputs(state) {
    citySel.value = state.city;
    fromSel.value = String(state.yearFrom);
    UI.syncYearDropdowns(fromSel, toSel, state.yearFrom, state.yearTo);
  }

  function renderMatrixFromDoc(scopeDoc) {
    var pairs = scopeDoc.pairs || {};
    var html = '<table class="data-table"><thead><tr><th>Metric</th>';
    CORR_METRICS.forEach(function (m) { html += '<th class="num">' + m.label + '</th>'; });
    html += '</tr></thead><tbody>';

    CORR_METRICS.forEach(function (m1) {
      html += '<tr><td>' + m1.label + '</td>';
      CORR_METRICS.forEach(function (m2) {
        var rVal = 1.0;
        if (m1.key !== m2.key) {
          var k1 = m1.key + '|' + m2.key;
          var k2 = m2.key + '|' + m1.key;
          rVal = pairs[k1] !== undefined ? pairs[k1] : (pairs[k2] !== undefined ? pairs[k2] : 0);
        }
        html += '<td class="corr-cell ' + corrShade(rVal) + '">' + Number(rVal).toFixed(2) + '</td>';
      });
      html += '</tr>';
    });
    html += '</tbody></table>';
    document.getElementById('corr-matrix-wrap').innerHTML = html;

    if (scopeDoc.top_pairs && scopeDoc.top_pairs.length) {
      topPairsEl.textContent = 'Strongest pairs overall: ' + scopeDoc.top_pairs.join(' | ');
    } else {
      topPairsEl.textContent = '';
    }
  }

  function render() {
    if (!dataset) return;
    var state = UI.getFilters();
    summaryEl.textContent = UI.formatFilterSummary(state);
    resetBtn.classList.toggle('hidden', UI.isDefaultFilters(state, function () {
      return xSel.value === 'mean_temp' && ySel.value === 'mean_humidity';
    }));

    var scopeKey = state.city === 'all' ? 'ALL' : state.city;
    var corrDoc = (dataset.correlation || []).filter(function (d) { return d.scope === scopeKey; })[0];

    var rows = dataset.yearly.filter(function (r) {
      return (state.city === 'all' || r.city === state.city) &&
        r.year >= state.yearFrom && r.year <= state.yearTo;
    });

    if (corrDoc && state.yearFrom === 2000 && state.yearTo >= 2018) {
      document.getElementById('corr-source-note').textContent = 'Full-dataset Pearson r (from MongoDB)';
      renderMatrixFromDoc(corrDoc);
    } else if (rows.length >= 2) {
      document.getElementById('corr-source-note').textContent = 'Yearly-aggregate Pearson r for selected range';
      topPairsEl.textContent = '';
      var html = '<table class="data-table"><thead><tr><th>Metric</th>';
      CORR_METRICS.forEach(function (m) { html += '<th class="num">' + m.label + '</th>'; });
      html += '</tr></thead><tbody>';

      CORR_METRICS.forEach(function (m1) {
        var xs = rows.map(function (r) { return Number(r[m1.yearlyKey] || 0); });
        html += '<tr><td>' + m1.label + '</td>';
        CORR_METRICS.forEach(function (m2) {
          var ys = rows.map(function (r) { return Number(r[m2.yearlyKey] || 0); });
          var rVal = DataStore.pearsonCorrelation(xs, ys);
          html += '<td class="corr-cell ' + corrShade(rVal) + '">' + rVal.toFixed(2) + '</td>';
        });
        html += '</tr>';
      });
      html += '</tbody></table>';
      document.getElementById('corr-matrix-wrap').innerHTML = html;
    } else {
      document.getElementById('corr-matrix-wrap').innerHTML = '<div class="empty-state">Select at least two rows to compute correlations.</div>';
    }

    var xKey = xSel.value;
    var yKey = ySel.value;
    var xLbl = (metricByYearlyKey(xKey) || {}).label || xKey;
    var yLbl = (metricByYearlyKey(yKey) || {}).label || yKey;
    document.getElementById('scatter-title').textContent = yLbl + ' vs ' + xLbl;

    var points = rows.map(function (r) {
      return { x: Number(r[xKey] || 0), y: Number(r[yKey] || 0), label: r.city + ' ' + r.year };
    });

    Charts.drawScatterChart(document.getElementById('chart-scatter'), points, {
      height: 290,
      xLabel: xLbl,
      yLabel: yLbl
    });

    scatterPanel.setTableHtml(
      '<table class="data-table"><thead><tr><th>Station-year</th><th class="num">' + xLbl + '</th><th class="num">' + yLbl + '</th></tr></thead><tbody>' +
      points.map(function (p) {
        return '<tr><td>' + p.label + '</td><td class="num">' + UI.fmtMean(p.x) + '</td><td class="num">' + UI.fmtMean(p.y) + '</td></tr>';
      }).join('') +
      '</tbody></table>'
    );
  }

  function handleFilterChange() {
    var yFrom = Number(fromSel.value);
    UI.syncYearDropdowns(fromSel, toSel, yFrom, toSel.value);
    UI.setFilters({ city: citySel.value, yearFrom: yFrom, yearTo: Number(toSel.value) });
    render();
  }

  citySel.addEventListener('change', handleFilterChange);
  fromSel.addEventListener('change', handleFilterChange);
  toSel.addEventListener('change', handleFilterChange);
  xSel.addEventListener('change', render);
  ySel.addEventListener('change', render);

  resetBtn.addEventListener('click', function () {
    var def = UI.resetFilters();
    applyStateToInputs(def);
    xSel.value = 'mean_temp';
    ySel.value = 'mean_humidity';
    render();
    UI.notify('Filters reset to all cities and 2000 to 2018.');
  });

  function loadAndInit() {
    UI.showLoading();
    DataStore.load().then(function (data) {
      UI.clearStatus();
      dataset = data;
      if (citySel.options.length <= 1) populateControls(data);
      render();
    }).catch(function (err) {
      UI.showError(err.message || 'Unable to load relationship data.', loadAndInit);
    });
  }
  loadAndInit();
})();
