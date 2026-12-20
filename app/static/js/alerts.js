(function () {
  var METRIC_META = {
    mean_temp: { label: 'Mean temperature', unit: 'degrees C' },
    mean_humidity: { label: 'Mean humidity', unit: 'percent' },
    mean_aqi: { label: 'Mean AQI', unit: 'AQI' },
    max_wind: { label: 'Max wind speed', unit: 'km/h' },
    total_precip: { label: 'Total precipitation', unit: 'mm' }
  };
  var CITIES = [
    'Lahore', 'Faisalabad', 'Multan', 'Islamabad', 'Quetta',
    'Peshawar', 'Sialkot', 'Hyderabad', 'Karachi', 'Rawalpindi'
  ];
  var emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  var pendingDeleteId = null;

  var citySel = document.getElementById('al-city');
  var metricSel = document.getElementById('al-metric');
  var opSel = document.getElementById('al-op');
  var thrInput = document.getElementById('al-threshold');
  var unitEl = document.getElementById('al-unit');
  var previewEl = document.getElementById('al-preview');
  var sevSel = document.getElementById('al-severity');
  var emailInput = document.getElementById('al-email');
  var thrErr = document.getElementById('al-threshold-err');
  var emailErr = document.getElementById('al-email-err');
  var submitBtn = document.getElementById('al-submit');
  var rulesContainer = document.getElementById('rules-container');
  var eventsContainer = document.getElementById('events-container');

  CITIES.forEach(function (c) {
    var opt = document.createElement('option');
    opt.value = c;
    opt.textContent = c;
    citySel.appendChild(opt);
  });

  function severityLabel(sev) {
    if (sev === 'danger') return 'High';
    if (sev === 'warn') return 'Medium';
    return 'Low';
  }

  function updatePreview() {
    var m = METRIC_META[metricSel.value] || { label: metricSel.value, unit: '' };
    unitEl.textContent = m.unit;
    var cityTxt = citySel.value === 'all' ? 'All cities' : citySel.value;
    var dirTxt = opSel.value === '>' ? 'above' : 'below';
    var valTxt = thrInput.value.trim();
    if (!valTxt || isNaN(Number(valTxt))) {
      previewEl.textContent = 'Rule preview: Notify when ' + m.label.toLowerCase() + ' in ' + cityTxt + ' goes ' + dirTxt + ' [enter value] ' + m.unit + '.';
    } else {
      previewEl.textContent = 'Rule preview: Notify (' + severityLabel(sevSel.value) + ') when ' + m.label.toLowerCase() + ' in ' + cityTxt + ' goes ' + dirTxt + ' ' + valTxt + ' ' + m.unit + '.';
    }
  }

  function validateThreshold() {
    var val = thrInput.value.trim();
    if (!val || isNaN(Number(val))) {
      thrErr.textContent = 'Enter a numeric threshold value (for example 26.5).';
      return false;
    }
    thrErr.textContent = '';
    return true;
  }

  function validateEmail() {
    var val = emailInput.value.trim();
    if (val && !emailPattern.test(val)) {
      emailErr.textContent = 'Enter a valid email address or leave this field blank.';
      return false;
    }
    emailErr.textContent = '';
    return true;
  }

  thrInput.addEventListener('blur', validateThreshold);
  emailInput.addEventListener('blur', validateEmail);
  [metricSel, citySel, opSel, thrInput, sevSel].forEach(function (el) {
    el.addEventListener('input', updatePreview);
    el.addEventListener('change', updatePreview);
  });

  function loadRules() {
    fetch('/api/alerts/rules', { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (data) { renderRules(data.rules || []); });
  }

  function loadEvents() {
    fetch('/api/alerts/events', { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (data) { renderEvents(data.events || []); });
  }

  function renderRules(rules) {
    if (rules.length === 0) {
      rulesContainer.innerHTML =
        '<div class="empty-state">No alert rules saved yet. ' +
        '<button type="button" class="text-link-btn" id="empty-focus-rule">Create a rule above</button></div>';
      var focusBtn = document.getElementById('empty-focus-rule');
      if (focusBtn) focusBtn.addEventListener('click', function () { thrInput.focus(); });
      return;
    }

    var rows = rules.map(function (r) {
      var m = METRIC_META[r.metric] || { label: r.metric, unit: '' };
      var sevClass = 'status-' + r.severity;
      var dirTxt = r.op === '>' ? 'above' : 'below';
      var actionsHtml = pendingDeleteId === r.id
        ? '<span class="confirm-row"><span>Delete rule?</span>' +
          '<button type="button" class="btn btn-small" data-confirm-del="' + r.id + '">Confirm</button>' +
          '<button type="button" class="btn btn-small" data-cancel-del="' + r.id + '">Cancel</button></span>'
        : '<button type="button" class="btn btn-small" data-toggle="' + r.id + '">' + (r.enabled ? 'Disable' : 'Enable') + '</button> ' +
          '<button type="button" class="btn btn-small" data-ask-del="' + r.id + '">Delete</button>';

      return '<tr>' +
        '<td>' + (r.city === 'all' ? 'All cities' : r.city) + '</td>' +
        '<td>' + m.label + '</td>' +
        '<td class="mono">' + dirTxt + ' ' + r.threshold + ' ' + m.unit + '</td>' +
        '<td class="' + sevClass + '">' + severityLabel(r.severity) + '</td>' +
        '<td class="muted">' + (r.email || '-') + '</td>' +
        '<td>' + (r.enabled ? 'Enabled' : 'Disabled') + '</td>' +
        '<td style="text-align:right;">' + actionsHtml + '</td>' +
        '</tr>';
    }).join('');

    rulesContainer.innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr>' +
      '<th>City</th><th>Metric</th><th>Condition</th><th>Severity</th><th>Email</th><th>Status</th><th>Actions</th>' +
      '</tr></thead><tbody>' + rows + '</tbody></table></div>';

    rulesContainer.querySelectorAll('[data-toggle]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-toggle');
        fetch('/api/alerts/rules/' + id + '/toggle', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'X-CSRF-Token': UI.csrfToken() }
        }).then(function () {
          loadRules();
          UI.notify('Alert rule status updated.');
        });
      });
    });

    rulesContainer.querySelectorAll('[data-ask-del]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pendingDeleteId = btn.getAttribute('data-ask-del');
        renderRules(rules);
      });
    });

    rulesContainer.querySelectorAll('[data-cancel-del]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pendingDeleteId = null;
        renderRules(rules);
      });
    });

    rulesContainer.querySelectorAll('[data-confirm-del]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-confirm-del');
        var deleted = rules.filter(function (r) { return r.id === id; })[0];
        pendingDeleteId = null;
        fetch('/api/alerts/rules/' + id, {
          method: 'DELETE',
          credentials: 'same-origin',
          headers: { 'X-CSRF-Token': UI.csrfToken() }
        }).then(function () {
          loadRules();
          UI.notify('Alert rule deleted.', {
            onUndo: function () {
              if (!deleted) return;
              fetch('/api/alerts/rules', {
                method: 'POST',
                credentials: 'same-origin',
                headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': UI.csrfToken() },
                body: JSON.stringify(deleted)
              }).then(function () {
                loadRules();
                UI.notify('Alert rule restored.');
              });
            }
          });
        });
      });
    });
  }

  function renderEvents(events) {
    if (events.length === 0) {
      eventsContainer.innerHTML =
        '<div class="empty-state">No alert events recorded yet. ' +
        '<button type="button" class="text-link-btn" id="empty-check-now">Run Check now</button> to evaluate enabled rules.</div>';
      var btn = document.getElementById('empty-check-now');
      if (btn) btn.addEventListener('click', runCheckNow);
      return;
    }

    var rows = events.map(function (ev) {
      var m = METRIC_META[ev.metric] || { label: ev.metric, unit: '' };
      var sevClass = 'status-' + ev.severity;
      return '<tr>' +
        '<td class="mono">' + ev.checked_at + '</td>' +
        '<td>' + ev.city + '</td>' +
        '<td class="mono">' + ev.period + '</td>' +
        '<td>' + m.label + '</td>' +
        '<td class="num">' + UI.fmtMean(ev.actual) + ' ' + m.unit + '</td>' +
        '<td class="mono muted">' + ev.op + ' ' + ev.threshold + '</td>' +
        '<td class="' + sevClass + '">' + severityLabel(ev.severity) + '</td>' +
        '<td class="muted">' + (ev.email_status || '-') + '</td>' +
        '</tr>';
    }).join('');

    eventsContainer.innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr>' +
      '<th>Checked at</th><th>City</th><th>Period</th><th>Metric</th><th class="num">Observed</th><th>Rule</th><th>Severity</th><th>Email</th>' +
      '</tr></thead><tbody>' + rows + '</tbody></table></div>';
  }

  function runCheckNow() {
    fetch('/api/alerts/check', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'X-CSRF-Token': UI.csrfToken() }
    }).then(function (r) { return r.json(); }).then(function (res) {
      loadEvents();
      UI.notify('Checked ' + res.checked + ' enabled rule(s); ' + res.created + ' new event(s) recorded.');
    });
  }

  document.getElementById('alert-form').addEventListener('submit', function (e) {
    e.preventDefault();
    if (!validateThreshold() || !validateEmail()) return;

    submitBtn.disabled = true;
    fetch('/api/alerts/rules', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': UI.csrfToken() },
      body: JSON.stringify({
        city: citySel.value,
        metric: metricSel.value,
        op: opSel.value,
        threshold: Number(thrInput.value.trim()),
        severity: sevSel.value,
        email: emailInput.value.trim()
      })
    }).then(function (r) {
      submitBtn.disabled = false;
      if (!r.ok) return r.json().then(function (d) { throw new Error(d.error || 'Failed to save rule'); });
      thrInput.value = '';
      emailInput.value = '';
      updatePreview();
      loadRules();
      UI.notify('Alert rule saved.');
    }).catch(function (err) {
      submitBtn.disabled = false;
      thrErr.textContent = err.message;
    });
  });

  document.getElementById('al-check-now').addEventListener('click', runCheckNow);

  document.getElementById('al-clear-events').addEventListener('click', function () {
    fetch('/api/alerts/events', {
      method: 'DELETE',
      credentials: 'same-origin',
      headers: { 'X-CSRF-Token': UI.csrfToken() }
    }).then(function () {
      loadEvents();
      UI.notify('Alert event history cleared.');
    });
  });

  updatePreview();
  loadRules();
  loadEvents();
})();
