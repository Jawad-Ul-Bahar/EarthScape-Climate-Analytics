(function () {
  var dataset = null;
  var citySel = document.getElementById('fc-city');
  var metricSel = document.getElementById('fc-metric');
  var summaryEl = document.getElementById('fc-filter-summary');
  var resetBtn = document.getElementById('fc-reset-filters');
  var modelNote = document.getElementById('fc-model-note');

  var forecastPanel = UI.setupChartPanel(
    'panel-forecast',
    'chart-forecast',
    'table-forecast',
    'Solid line shows observed yearly averages; dashed line shows the winning ML model fit and 5-year projection.'
  );

  var tableCtrl = UI.createTableController({
    tableId: 'forecast-table',
    defaultSortKey: 'slopeDecade',
    defaultSortDir: 'desc',
    pageSize: 15,
    emptyHtml: 'No ML forecasts stored. Run: uv run python -m ml.retrain',
    columns: [
      { key: 'city', label: 'City' },
      { key: 'modelName', label: 'Best model' },
      { key: 'mae', label: 'Holdout MAE', numeric: true, render: function (r) { return r.mae.toFixed(3); } },
      {
        key: 'slopeDecade',
        label: 'Slope (/ decade)',
        numeric: true,
        render: function (r) { return (r.slopeDecade >= 0 ? '+' : '') + r.slopeDecade.toFixed(2); }
      },
      { key: 'projLast', label: 'Final projected', numeric: true, render: function (r) { return UI.fmtMean(r.projLast); } }
    ]
  });

  function getCitySeries(city, metric) {
    var mlRows = (dataset.ml_forecast || []).filter(function (r) {
      return r.city === city && r.metric === metric;
    }).sort(function (a, b) { return a.year - b.year; });

    if (mlRows.length > 0) {
      var obs = mlRows.filter(function (r) { return r.observed !== null && r.observed !== undefined; })
        .map(function (r) { return { x: r.year, y: r.observed, label: String(r.year) }; });
      var pred = mlRows.map(function (r) { return { x: r.year, y: r.value, label: String(r.year) }; });
      return {
        obs: obs,
        pred: pred,
        modelName: mlRows[0].model_name,
        mae: mlRows[0].mae,
        slopeDecade: mlRows[0].slope_per_decade
      };
    }

    var rows = dataset.yearly.filter(function (r) { return r.city === city; }).sort(function (a, b) { return a.year - b.year; });
    var field = metric === 'aqi' ? 'mean_aqi' : (metric === 'precipitation' ? 'total_precip' : 'mean_temp');
    var pts = rows.map(function (r) { return { x: r.year, y: r[field], label: String(r.year) }; });
    var fit = DataStore.linearRegression(pts);
    var lastY = pts.length ? pts[pts.length - 1].x : 2018;
    var proj = [];
    for (var y = 2000; y <= lastY + 5; y++) {
      proj.push({ x: y, y: fit.slope * y + fit.intercept, label: String(y) });
    }
    return { obs: pts, pred: proj, modelName: 'Linear baseline', mae: 0, slopeDecade: fit.slope * 10 };
  }

  function renderChart() {
    if (!dataset) return;
    var city = citySel.value;
    var metric = metricSel.value;
    var unit = metric === 'aqi' ? 'AQI' : (metric === 'precipitation' ? 'mm' : 'degrees C');
    var res = getCitySeries(city, metric);
    var sign = res.slopeDecade >= 0 ? '+' : '';

    summaryEl.textContent = 'Showing ' + city + ' (' + metric + '), 5-year projection';
    resetBtn.classList.toggle('hidden', city === dataset.meta.cities[0] && metric === 'temperature');
    modelNote.textContent = 'Best model: ' + res.modelName + ' (MAE ' + res.mae.toFixed(3) + ')';

    document.getElementById('fc-chart-title').textContent = city + ' ' + metric + ' projection';
    document.getElementById('fc-slope-badge').textContent = sign + res.slopeDecade.toFixed(2) + ' ' + unit + ' / decade';

    Charts.drawLineChart(document.getElementById('chart-forecast'), [
      { name: (metric === 'precipitation' ? 'Observed annual total (' : 'Observed yearly mean (') + unit + ')', colorVar: '--series-1', points: res.obs },
      { name: res.modelName + ' + 5y projection', colorVar: '--series-3', dashed: true, points: res.pred }
    ], {
      xLabel: 'Year',
      yLabel: metric === 'aqi' ? 'Mean AQI' : (metric === 'precipitation' ? 'Annual rainfall (mm)' : 'Temperature (degrees C)'),
      unit: unit,
      formatY: function (v) { return UI.fmtMean(v); },
      formatX: function (v) { return String(Math.round(v)); }
    });

    var obsLookup = {};
    res.obs.forEach(function (p) { obsLookup[p.x] = p.y; });
    forecastPanel.setTableHtml(
      '<table class="data-table"><thead><tr><th>Year</th><th class="num">Observed (' + unit + ')</th><th class="num">Model (' + unit + ')</th></tr></thead><tbody>' +
      res.pred.map(function (p) {
        var obs = obsLookup[p.x] !== undefined ? UI.fmtMean(obsLookup[p.x]) : '-';
        return '<tr><td class="mono">' + p.x + '</td><td class="num">' + obs + '</td><td class="num">' + UI.fmtMean(p.y) + '</td></tr>';
      }).join('') +
      '</tbody></table>'
    );
  }

  function renderTable() {
    var metric = metricSel.value;
    var summaryRows = dataset.meta.cities.map(function (city) {
      var res = getCitySeries(city, metric);
      var lastProj = res.pred.length ? res.pred[res.pred.length - 1].y : 0;
      return {
        city: city,
        modelName: res.modelName,
        mae: res.mae,
        slopeDecade: res.slopeDecade,
        projLast: lastProj
      };
    });
    tableCtrl.setRows(summaryRows, true);
  }

  citySel.addEventListener('change', function () {
    UI.setFilters({ city: citySel.value });
    renderChart();
  });
  metricSel.addEventListener('change', function () {
    renderChart();
    renderTable();
  });

  resetBtn.addEventListener('click', function () {
    if (!dataset) return;
    citySel.value = dataset.meta.cities[0];
    metricSel.value = 'temperature';
    UI.setFilters({ city: citySel.value });
    renderChart();
    renderTable();
    UI.notify('Forecast filters reset.');
  });

  function loadAndInit() {
    UI.showLoading();
    DataStore.load().then(function (data) {
      UI.clearStatus();
      dataset = data;
      if (citySel.options.length === 0) {
        data.meta.cities.forEach(function (c) {
          var opt = document.createElement('option');
          opt.value = c;
          opt.textContent = c;
          citySel.appendChild(opt);
        });
      }
      var saved = UI.getFilters().city;
      citySel.value = (saved !== 'all' && data.meta.cities.indexOf(saved) !== -1) ? saved : data.meta.cities[0];
      renderChart();
      renderTable();
    }).catch(function (err) {
      UI.showError(err.message || 'Unable to load forecast data.', loadAndInit);
    });
  }
  loadAndInit();
})();
