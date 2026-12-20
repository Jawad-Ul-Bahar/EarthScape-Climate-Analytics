(function () {
  var COND_SERIES = [
    { key: 'Clear', label: 'Clear', colorVar: '--series-1' },
    { key: 'Partly Cloudy', label: 'Partly Cloudy', colorVar: '--series-6' },
    { key: 'Cloudy', label: 'Cloudy', colorVar: '--series-7' },
    { key: 'Rain', label: 'Rain', colorVar: '--series-2' },
    { key: 'Haze', label: 'Haze', colorVar: '--series-3' },
    { key: 'Thunderstorm', label: 'Thunderstorm', colorVar: '--series-4' },
    { key: 'Fog', label: 'Fog', colorVar: '--series-5' }
  ];

  var dataset = null;
  var citySel = document.getElementById('ov-city');
  var fromSel = document.getElementById('ov-year-from');
  var toSel = document.getElementById('ov-year-to');
  var summaryEl = document.getElementById('ov-filter-summary');
  var resetBtn = document.getElementById('ov-reset-filters');

  var trendPanel = UI.setupChartPanel(
    'panel-temp-trend',
    'chart-temp-trend',
    'table-temp-trend',
    'Solid line shows observed yearly mean temperature in degrees C; dashed line shows the linear trend across those years.'
  );
  var aqiPanel = UI.setupChartPanel(
    'panel-city-aqi',
    'chart-city-aqi',
    'table-city-aqi',
    'Bars rank all 10 cities from highest to lowest mean AQI across the selected years.'
  );
  var condPanel = UI.setupChartPanel(
    'panel-city-cond',
    'chart-city-cond',
    'table-city-cond',
    'Each bar totals 100 percent of observations for that city, split by weather condition.'
  );

  function populateFilters(data) {
    data.meta.cities.forEach(function (city) {
      var opt = document.createElement('option');
      opt.value = city;
      opt.textContent = city;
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

  function heatClass(val, minT, maxT) {
    var ratio = (val - minT) / ((maxT - minT) || 1);
    if (ratio < 0.2) return 'heat-1';
    if (ratio < 0.4) return 'heat-2';
    if (ratio < 0.6) return 'heat-3';
    if (ratio < 0.8) return 'heat-4';
    return 'heat-5';
  }

  function renderNotable(rows) {
    var list = document.getElementById('notable-list');
    if (rows.length === 0) {
      list.innerHTML = '<li>No records match the current filter.</li>';
      return;
    }

    var cityStats = {};
    var condTotals = {};
    rows.forEach(function (r) {
      if (!cityStats[r.city]) cityStats[r.city] = { tempSum: 0, aqiSum: 0, n: 0 };
      cityStats[r.city].tempSum += r.mean_temp;
      cityStats[r.city].aqiSum += r.mean_aqi;
      cityStats[r.city].n += 1;
      Object.keys(r.conditions).forEach(function (k) {
        condTotals[k] = (condTotals[k] || 0) + r.conditions[k];
      });
    });

    var cities = Object.keys(cityStats);
    var hottest = cities.reduce(function (a, b) {
      return (cityStats[a].tempSum / cityStats[a].n) >= (cityStats[b].tempSum / cityStats[b].n) ? a : b;
    });
    var worstAqi = cities.reduce(function (a, b) {
      return (cityStats[a].aqiSum / cityStats[a].n) >= (cityStats[b].aqiSum / cityStats[b].n) ? a : b;
    });
    var topCond = Object.keys(condTotals).reduce(function (a, b) {
      return condTotals[a] >= condTotals[b] ? a : b;
    });
    var totalObs = Object.keys(condTotals).reduce(function (sum, k) { return sum + condTotals[k]; }, 0) || 1;

    var hottestVal = UI.fmtMean(cityStats[hottest].tempSum / cityStats[hottest].n);
    var aqiVal = UI.fmtMean(cityStats[worstAqi].aqiSum / cityStats[worstAqi].n);
    var condPct = UI.fmtMean((condTotals[topCond] / totalObs) * 100);

    list.innerHTML =
      '<li>Hottest city in this selection: ' + hottest + ' (' + hottestVal + ' degrees C mean).</li>' +
      '<li>Highest air pollution in this selection: ' + worstAqi + ' (' + aqiVal + ' mean AQI).</li>' +
      '<li>Most common weather condition: ' + topCond + ' (' + condPct + ' percent of observations).</li>';
  }

  function render() {
    if (!dataset) return;
    var state = UI.getFilters();
    summaryEl.textContent = UI.formatFilterSummary(state);
    var batchStreamEl = document.getElementById('ov-batch-stream');
    if (batchStreamEl && dataset.meta) {
      batchStreamEl.textContent = 'Batch records: ' + UI.fmtCount(dataset.meta.total_records || 0) +
        ', live readings today: ' + UI.fmtCount(dataset.meta.live_today || 0);
    }
    resetBtn.classList.toggle('hidden', UI.isDefaultFilters(state));

    var rows = dataset.yearly.filter(function (r) {
      return (state.city === 'all' || r.city === state.city) &&
        r.year >= state.yearFrom && r.year <= state.yearTo;
    });

    var baseTemp = dataset.yearly.reduce(function (s, r) { return s + r.mean_temp; }, 0) / dataset.yearly.length;
    var baseAqi = dataset.yearly.reduce(function (s, r) { return s + r.mean_aqi; }, 0) / dataset.yearly.length;

    document.getElementById('kpi-records').textContent = UI.fmtCount(dataset.meta.total_records);
    var uniqueCities = {};
    rows.forEach(function (r) { uniqueCities[r.city] = true; });
    document.getElementById('kpi-cities').textContent = String(Object.keys(uniqueCities).length);
    document.getElementById('kpi-range').textContent = state.yearFrom + ' to ' + state.yearTo;

    renderNotable(rows);

    if (rows.length === 0) {
      document.getElementById('kpi-temp').textContent = '-';
      document.getElementById('kpi-temp-cmp').textContent = '';
      document.getElementById('kpi-high-temp').textContent = '-';
      document.getElementById('kpi-high-meta').textContent = 'No matching rows';
      document.getElementById('kpi-aqi').textContent = '-';
      document.getElementById('kpi-aqi-cmp').textContent = '';
      return;
    }

    var sumT = 0;
    var sumAqi = 0;
    var highest = rows[0];
    rows.forEach(function (r) {
      sumT += r.mean_temp;
      sumAqi += r.mean_aqi;
      if (r.mean_temp > highest.mean_temp) highest = r;
    });

    var meanT = sumT / rows.length;
    var meanAqi = sumAqi / rows.length;
    var diffT = meanT - baseTemp;
    var diffAqi = meanAqi - baseAqi;

    document.getElementById('kpi-temp').textContent = UI.fmtMean(meanT) + ' C';
    document.getElementById('kpi-temp-cmp').textContent =
      (diffT >= 0 ? '+' : '') + UI.fmtMean(diffT) + ' C vs 2000 to 2018 avg';

    document.getElementById('kpi-high-temp').textContent = UI.fmtMean(highest.mean_temp) + ' C';
    document.getElementById('kpi-high-meta').textContent = highest.city + ', ' + highest.year;

    document.getElementById('kpi-aqi').textContent = UI.fmtMean(meanAqi);
    document.getElementById('kpi-aqi-cmp').textContent =
      (diffAqi >= 0 ? '+' : '') + UI.fmtMean(diffAqi) + ' vs 2000 to 2018 avg';

    var byYear = {};
    rows.forEach(function (r) {
      if (!byYear[r.year]) byYear[r.year] = { sum: 0, count: 0 };
      byYear[r.year].sum += r.mean_temp;
      byYear[r.year].count += 1;
    });
    var years = Object.keys(byYear).map(Number).sort(function (a, b) { return a - b; });
    var actualPts = years.map(function (y) {
      return { x: y, y: byYear[y].sum / byYear[y].count, label: String(y) };
    });
    var fit = DataStore.linearRegression(actualPts);
    var trendPts = years.map(function (y) {
      return { x: y, y: fit.slope * y + fit.intercept };
    });

    Charts.drawLineChart(document.getElementById('chart-temp-trend'), [
      { name: 'Mean temp (degrees C)', colorVar: '--series-1', points: actualPts },
      { name: 'Linear trend', colorVar: '--series-3', dashed: true, points: trendPts }
    ], {
      xLabel: 'Year',
      yLabel: 'Temperature (degrees C)',
      unit: 'degrees C',
      formatY: function (v) { return UI.fmtMean(v); },
      formatX: function (v) { return String(Math.round(v)); }
    });

    trendPanel.setTableHtml(
      '<table class="data-table"><thead><tr><th>Year</th><th class="num">Mean temp (degrees C)</th><th class="num">Trend (degrees C)</th></tr></thead><tbody>' +
      actualPts.map(function (p, i) {
        return '<tr><td class="mono">' + p.x + '</td><td class="num">' + UI.fmtMean(p.y) + '</td><td class="num">' + UI.fmtMean(trendPts[i].y) + '</td></tr>';
      }).join('') +
      '</tbody></table>'
    );

    var yearRows = dataset.yearly.filter(function (r) {
      return r.year >= state.yearFrom && r.year <= state.yearTo;
    });
    var byCity = {};
    yearRows.forEach(function (r) {
      if (!byCity[r.city]) byCity[r.city] = { aqiSum: 0, count: 0, conds: {} };
      byCity[r.city].aqiSum += r.mean_aqi;
      byCity[r.city].count += 1;
      Object.keys(r.conditions).forEach(function (k) {
        byCity[r.city].conds[k] = (byCity[r.city].conds[k] || 0) + r.conditions[k];
      });
    });

    var aqiItems = Object.keys(byCity).map(function (c) {
      return { label: c, value: byCity[c].aqiSum / byCity[c].count };
    }).sort(function (a, b) { return b.value - a.value; });

    Charts.drawHorizontalBarChart(document.getElementById('chart-city-aqi'), aqiItems, {
      colorVar: '--series-1',
      xLabel: 'Mean AQI',
      formatVal: function (v) { return UI.fmtMean(v); }
    });

    aqiPanel.setTableHtml(
      '<table class="data-table"><thead><tr><th>City</th><th class="num">Mean AQI</th></tr></thead><tbody>' +
      aqiItems.map(function (d) {
        return '<tr><td>' + d.label + '</td><td class="num">' + UI.fmtMean(d.value) + '</td></tr>';
      }).join('') +
      '</tbody></table>'
    );

    var condItems = dataset.meta.cities.filter(function (c) { return byCity[c]; }).map(function (c) {
      return { label: c, values: byCity[c].conds };
    });
    Charts.drawStackedBarChart(document.getElementById('chart-city-cond'), condItems, COND_SERIES, {
      xLabel: 'Share of observations (percent)'
    });

    condPanel.setTableHtml(
      '<table class="data-table"><thead><tr><th>City</th>' +
      COND_SERIES.map(function (s) { return '<th class="num">' + s.label + ' (%)</th>'; }).join('') +
      '</tr></thead><tbody>' +
      condItems.map(function (item) {
        var tot = COND_SERIES.reduce(function (acc, s) { return acc + (item.values[s.key] || 0); }, 0) || 1;
        return '<tr><td>' + item.label + '</td>' +
          COND_SERIES.map(function (s) {
            return '<td class="num">' + UI.fmtMean(((item.values[s.key] || 0) / tot) * 100) + '</td>';
          }).join('') + '</tr>';
      }).join('') +
      '</tbody></table>'
    );

    var minT = Math.min.apply(null, rows.map(function (r) { return r.mean_temp; }));
    var maxT = Math.max.apply(null, rows.map(function (r) { return r.mean_temp; }));
    var lookup = {};
    rows.forEach(function (r) { lookup[r.city + '_' + r.year] = r.mean_temp; });

    var citiesToShow = state.city === 'all' ? dataset.meta.cities : [state.city];
    var html = '<table class="data-table"><thead><tr><th>City</th>';
    years.forEach(function (y) { html += '<th class="num">' + y + '</th>'; });
    html += '</tr></thead><tbody>';

    citiesToShow.forEach(function (c) {
      html += '<tr><td>' + c + '</td>';
      years.forEach(function (y) {
        var val = lookup[c + '_' + y];
        if (val === undefined) {
          html += '<td class="num">-</td>';
        } else {
          html += '<td class="heat-cell ' + heatClass(val, minT, maxT) + '">' + UI.fmtMean(val) + '</td>';
        }
      });
      html += '</tr>';
    });
    html += '</tbody></table>';
    document.getElementById('heat-table-wrap').innerHTML = html;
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
