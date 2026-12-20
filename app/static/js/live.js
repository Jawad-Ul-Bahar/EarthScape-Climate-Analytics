(function () {
  var citySel = document.getElementById('live-city');
  var metricSel = document.getElementById('live-metric');
  var emptyEl = document.getElementById('live-empty');
  var tbody = document.getElementById('live-tbody');

  var livePanel = UI.setupChartPanel(
    'panel-live-chart',
    'chart-live',
    'table-live',
    'Shows the most recent 60 readings received by the stream simulator for the selected city and metric.'
  );

  function fetchLive() {
    var city = citySel.value;
    var metric = metricSel.value;
    var metricLabel = metricSel.options[metricSel.selectedIndex].text;

    fetch('/api/live?city=' + encodeURIComponent(city), { credentials: 'same-origin' })
      .then(function (res) {
        if (res.status === 401) { window.location.href = '/login'; return null; }
        return res.json();
      })
      .then(function (data) {
        if (!data) return;
        var latest = data.latest || [];
        var history = data.history || [];

        if (latest.length === 0) {
          emptyEl.classList.remove('hidden');
          tbody.innerHTML = '<tr><td colspan="10" class="muted" style="text-align:center; padding:16px;">No live readings yet.</td></tr>';
          document.getElementById('chart-live').innerHTML = '<div class="empty-state">Waiting for live readings.</div>';
          return;
        }

        emptyEl.classList.add('hidden');
        tbody.innerHTML = latest.map(function (r) {
          var anomCls = r.is_anomaly ? 'status-danger' : 'status-ok';
          var anomTxt = r.is_anomaly ? 'Anomaly' : 'Normal';
          return '<tr>' +
            '<td>' + r.City + '</td>' +
            '<td class="mono">' + r.timestamp + '</td>' +
            '<td class="num">' + UI.fmtMean(r.Temperature_C) + '</td>' +
            '<td class="num">' + UI.fmtMean(r.Humidity_Pct) + '</td>' +
            '<td class="num">' + UI.fmtMean(r.Pressure_hPa) + '</td>' +
            '<td class="num">' + UI.fmtMean(r.Wind_Speed_kmh) + '</td>' +
            '<td class="num">' + UI.fmtMean(r.Precipitation_mm) + '</td>' +
            '<td class="num">' + UI.fmtCount(r.AQI) + '</td>' +
            '<td>' + r.Condition + '</td>' +
            '<td class="' + anomCls + '">' + anomTxt + '</td>' +
            '</tr>';
        }).join('');

        document.getElementById('live-chart-title').textContent = city + ' - ' + metricLabel + ' (last ' + history.length + ' readings)';
        var pts = history.map(function (r, idx) {
          return { x: idx + 1, y: Number(r[metric]), label: r.timestamp };
        });

        Charts.drawLineChart(document.getElementById('chart-live'), [
          { name: metricLabel, colorVar: '--series-1', points: pts }
        ], {
          xLabel: 'Reading sequence',
          yLabel: metricLabel,
          formatX: function (v) { return String(Math.round(v)); },
          formatY: function (v) { return UI.fmtMean(v); }
        });

        livePanel.setTableHtml(
          '<table class="data-table"><thead><tr><th>Timestamp</th><th class="num">' + metricLabel + '</th><th>Condition</th></tr></thead><tbody>' +
          history.slice().reverse().map(function (r) {
            return '<tr><td class="mono">' + r.timestamp + '</td><td class="num">' + UI.fmtMean(r[metric]) + '</td><td>' + r.Condition + '</td></tr>';
          }).join('') +
          '</tbody></table>'
        );
      })
      .catch(function () {});
  }

  citySel.addEventListener('change', fetchLive);
  metricSel.addEventListener('change', fetchLive);

  fetchLive();

  // Real-time updates with Server-Sent Events. If the stream cannot
  // be opened, fall back to checking the API every 5 seconds.
  var pollTimer = null;
  function startPolling() {
    if (!pollTimer) pollTimer = setInterval(fetchLive, 5000);
  }
  if (window.EventSource) {
    var stream = new EventSource('/api/live/stream?city=all', { withCredentials: true });
    var refreshQueued = false;
    stream.addEventListener('reading', function () {
      if (refreshQueued) return;
      refreshQueued = true;
      setTimeout(function () { refreshQueued = false; fetchLive(); }, 600);
    });
    stream.onerror = function () {
      stream.close();
      startPolling();
    };
  } else {
    startPolling();
  }
})();
