(function () {
  var usersContainer = document.getElementById('users-container');
  var systemContainer = document.getElementById('system-container');

  if (usersContainer) {
    var pendingDeleteId = null;

    function loadUsers() {
      fetch('/api/admin/users', { credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (data) { renderUsers(data.users || [], data.current_user_id); });
    }

    function renderUsers(users, currentId) {
      if (users.length === 0) {
        usersContainer.innerHTML = '<div class="empty-state">No users found in database.</div>';
        return;
      }

      var rows = users.map(function (u) {
        var isSelf = u.id === currentId;
        var statusCls = u.active ? 'status-ok' : 'muted';
        var actionHtml = '';
        if (isSelf) {
          actionHtml = '<span class="muted">Current user</span>';
        } else if (pendingDeleteId === u.id) {
          actionHtml = '<span class="confirm-row"><span>Delete user?</span>' +
            '<button type="button" class="btn btn-small" data-confirm-del="' + u.id + '">Confirm</button>' +
            '<button type="button" class="btn btn-small" data-cancel-del="' + u.id + '">Cancel</button></span>';
        } else {
          var nextRole = u.role === 'admin' ? 'analyst' : 'admin';
          actionHtml =
            '<button type="button" class="btn btn-small" data-role-id="' + u.id + '" data-next-role="' + nextRole + '">Make ' + nextRole + '</button> ' +
            '<button type="button" class="btn btn-small" data-toggle-id="' + u.id + '">' + (u.active ? 'Deactivate' : 'Activate') + '</button> ' +
            '<button type="button" class="btn btn-small" data-ask-del="' + u.id + '">Delete</button>';
        }

        return '<tr>' +
          '<td>' + u.name + '</td>' +
          '<td class="mono">' + u.email + '</td>' +
          '<td>' + u.role + '</td>' +
          '<td class="' + statusCls + '">' + (u.active ? 'Active' : 'Inactive') + '</td>' +
          '<td class="num">' + u.last_active + '</td>' +
          '<td style="text-align:right;">' + actionHtml + '</td>' +
          '</tr>';
      }).join('');

      usersContainer.innerHTML =
        '<div class="table-wrap"><table class="data-table"><thead><tr>' +
        '<th>Name</th><th>Email</th><th>Role</th><th>Status</th><th class="num">Last Active</th><th>Actions</th>' +
        '</tr></thead><tbody>' + rows + '</tbody></table></div>';

      usersContainer.querySelectorAll('[data-role-id]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = btn.getAttribute('data-role-id');
          var role = btn.getAttribute('data-next-role');
          fetch('/api/admin/users/' + id + '/role', {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': UI.csrfToken() },
            body: JSON.stringify({ role: role })
          }).then(function () {
            loadUsers();
            UI.notify('User role updated.');
          });
        });
      });

      usersContainer.querySelectorAll('[data-toggle-id]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = btn.getAttribute('data-toggle-id');
          fetch('/api/admin/users/' + id + '/toggle', {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'X-CSRF-Token': UI.csrfToken() }
          }).then(function () {
            loadUsers();
            UI.notify('User status updated.');
          });
        });
      });

      usersContainer.querySelectorAll('[data-ask-del]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          pendingDeleteId = btn.getAttribute('data-ask-del');
          renderUsers(users, currentId);
        });
      });

      usersContainer.querySelectorAll('[data-cancel-del]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          pendingDeleteId = null;
          renderUsers(users, currentId);
        });
      });

      usersContainer.querySelectorAll('[data-confirm-del]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = btn.getAttribute('data-confirm-del');
          pendingDeleteId = null;
          fetch('/api/admin/users/' + id, {
            method: 'DELETE',
            credentials: 'same-origin',
            headers: { 'X-CSRF-Token': UI.csrfToken() }
          }).then(function () {
            loadUsers();
            UI.notify('User deleted.');
          });
        });
      });
    }

    loadUsers();
  }

  if (systemContainer) {
    var maintForm = document.getElementById('maint-form');
    var maintText = document.getElementById('maint-text');
    var maintDate = document.getElementById('maint-date');

    function loadSystem() {
      fetch('/api/admin/system', { credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (d.maintenance) {
            maintText.value = d.maintenance.text || '';
            maintDate.value = d.maintenance.date || '';
          }

          var colRows = Object.keys(d.collections || {}).map(function (k) {
            return '<tr><td class="mono">' + k + '</td><td class="num">' + UI.fmtCount(d.collections[k]) + '</td></tr>';
          }).join('');

          var jobRows = (d.jobs || []).map(function (j) {
            return '<tr><td class="mono">' + j.timestamp + '</td><td>' + j.job + ' (' + j.mode + ')</td><td class="num">' + j.duration_sec + ' s</td></tr>';
          }).join('') || '<tr><td colspan="3" class="muted">No MapReduce jobs logged yet.</td></tr>';

          var ingRows = (d.ingests || []).map(function (i) {
            return '<tr><td class="mono">' + i.timestamp + '</td><td>' + i.file_name + ' (' + i.format + ')</td><td class="num">' + UI.fmtCount(i.rows_out) + ' rows (' + i.duration_sec + ' s)</td></tr>';
          }).join('') || '<tr><td colspan="3" class="muted">No ingestions logged yet.</td></tr>';

          var mlRows = (d.ml_runs || []).map(function (m) {
            return '<tr><td class="mono">' + m.timestamp + '</td><td>' + m.version + '</td><td class="num">' + m.duration_sec + ' s</td></tr>';
          }).join('') || '<tr><td colspan="3" class="muted">No ML runs logged yet.</td></tr>';

          var logsText = (d.log_lines || []).join('\n') || 'No log entries yet.';

          systemContainer.innerHTML =
            '<section class="kpi-strip">' +
              '<div class="kpi-cell"><div class="kpi-label">CPU Usage</div><div class="kpi-value">' + d.resources.cpu_percent + '%</div></div>' +
              '<div class="kpi-cell"><div class="kpi-label">Memory Usage</div><div class="kpi-value">' + d.resources.memory_percent + '%</div></div>' +
              '<div class="kpi-cell"><div class="kpi-label">Avg Response (24h)</div><div class="kpi-value">' + d.perf.avg_ms + ' ms</div></div>' +
              '<div class="kpi-cell"><div class="kpi-label">Slowest (24h)</div><div class="kpi-value">' + d.perf.max_ms + ' ms</div></div>' +
              '<div class="kpi-cell"><div class="kpi-label">Requests (24h)</div><div class="kpi-value">' + UI.fmtCount(d.perf.count) + '</div></div>' +
              '<div class="kpi-cell"><div class="kpi-label">Data Source</div><div class="kpi-value" style="font-size:14px;">' + (d.data_meta.source || 'none') + '</div></div>' +
            '</section>' +
            '<div class="grid-2">' +
              '<section class="panel"><div class="panel-header"><h2>Collections</h2></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Collection</th><th class="num">Documents</th></tr></thead><tbody>' + colRows + '</tbody></table></div></section>' +
              '<section class="panel"><div class="panel-header"><h2>Recent Jobs &amp; Ingestions</h2></div><div class="table-wrap"><table class="data-table"><thead><tr><th>Time</th><th>Task</th><th class="num">Result</th></tr></thead><tbody>' + jobRows + ingRows + mlRows + '</tbody></table></div></section>' +
            '</div>' +
            '<section class="panel"><div class="panel-header"><h2>Recent logs/app.log (last 20 lines)</h2></div><pre class="mono" style="margin:0; font-size:12px; overflow-x:auto;">' + logsText.replace(/</g, '&lt;') + '</pre></section>';
        });
    }

    maintForm.addEventListener('submit', function (e) {
      e.preventDefault();
      fetch('/api/admin/maintenance', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': UI.csrfToken() },
        body: JSON.stringify({ text: maintText.value.trim(), date: maintDate.value.trim() })
      }).then(function () {
        UI.notify('Maintenance notice saved. Refresh to see banner.');
      });
    });

    loadSystem();
  }
})();
