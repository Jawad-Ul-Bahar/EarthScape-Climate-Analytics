(function () {
  var isAdmin = (document.body.getAttribute('data-role') || '').toLowerCase() === 'admin';
  var container = document.getElementById('tickets-container');
  var countEl = document.getElementById('sup-count');
  var subjectInput = document.getElementById('sup-subject');
  var messageInput = document.getElementById('sup-message');
  var subErr = document.getElementById('sup-subject-err');
  var msgErr = document.getElementById('sup-message-err');
  var submitBtn = document.getElementById('sup-submit');
  var pendingDeleteId = null;

  function validateSubject() {
    if (!subjectInput.value.trim()) {
      subErr.textContent = 'Enter a short subject describing the issue.';
      return false;
    }
    subErr.textContent = '';
    return true;
  }

  function validateMessage() {
    var msg = messageInput.value.trim();
    if (!msg || msg.length < 10) {
      msgErr.textContent = 'Enter at least 10 characters explaining what happened.';
      return false;
    }
    msgErr.textContent = '';
    return true;
  }

  subjectInput.addEventListener('blur', validateSubject);
  messageInput.addEventListener('blur', validateMessage);

  function loadTickets() {
    fetch('/api/support/tickets', { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (data) { renderTickets(data.tickets || []); });
  }

  function statusClass(st) {
    if (st === 'closed') return 'status-ok';
    if (st === 'in progress') return 'status-warn';
    return 'muted';
  }

  function renderTickets(tickets) {
    countEl.textContent = tickets.length + (tickets.length === 1 ? ' ticket' : ' tickets');

    if (tickets.length === 0) {
      container.innerHTML =
        '<div class="empty-state">No support tickets submitted yet. ' +
        '<button type="button" class="text-link-btn" id="empty-focus-ticket">Write your first ticket</button></div>';
      var btn = document.getElementById('empty-focus-ticket');
      if (btn) btn.addEventListener('click', function () { subjectInput.focus(); });
      return;
    }

    var rows = tickets.map(function (t) {
      var actionHtml = pendingDeleteId === t.id
        ? '<span class="confirm-row"><span>Delete?</span>' +
          '<button type="button" class="btn btn-small" data-confirm-del="' + t.id + '">Confirm</button>' +
          '<button type="button" class="btn btn-small" data-cancel-del="' + t.id + '">Cancel</button></span>'
        : '<button type="button" class="btn btn-small" data-ask-del="' + t.id + '">Delete</button>';

      var replyCell = t.reply || '-';
      if (isAdmin) {
        replyCell =
          '<div style="display:flex; gap:6px; align-items:center;">' +
            '<select class="btn btn-small" data-status-for="' + t.id + '">' +
              '<option value="open"' + (t.status === 'open' ? ' selected' : '') + '>open</option>' +
              '<option value="in progress"' + (t.status === 'in progress' ? ' selected' : '') + '>in progress</option>' +
              '<option value="closed"' + (t.status === 'closed' ? ' selected' : '') + '>closed</option>' +
            '</select>' +
            '<input type="text" class="btn btn-small" style="min-width:130px; text-align:left;" data-reply-for="' + t.id + '" value="' + (t.reply || '').replace(/"/g, '&quot;') + '" placeholder="Reply">' +
            '<button type="button" class="btn btn-small" data-save-reply="' + t.id + '">Save</button>' +
          '</div>';
      }

      return '<tr>' +
        '<td class="mono">' + t.created_at + '</td>' +
        (isAdmin ? '<td>' + (t.user_name || '-') + '</td>' : '') +
        '<td>' + t.category + '</td>' +
        '<td>' + t.subject + '</td>' +
        '<td class="' + statusClass(t.status) + '">' + t.status + '</td>' +
        '<td>' + replyCell + '</td>' +
        '<td style="text-align:right;">' + actionHtml + '</td>' +
        '</tr>';
    }).join('');

    container.innerHTML =
      '<div class="table-wrap"><table class="data-table"><thead><tr>' +
      '<th>Created</th>' + (isAdmin ? '<th>User</th>' : '') + '<th>Category</th><th>Subject</th><th>Status</th><th>Reply</th><th>Actions</th>' +
      '</tr></thead><tbody>' + rows + '</tbody></table></div>';

    container.querySelectorAll('[data-save-reply]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-save-reply');
        var st = container.querySelector('[data-status-for="' + id + '"]').value;
        var rep = container.querySelector('[data-reply-for="' + id + '"]').value;
        fetch('/api/support/tickets/' + id + '/reply', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': UI.csrfToken() },
          body: JSON.stringify({ status: st, reply: rep })
        }).then(function () {
          loadTickets();
          UI.notify('Ticket updated.');
        });
      });
    });

    container.querySelectorAll('[data-ask-del]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pendingDeleteId = btn.getAttribute('data-ask-del');
        renderTickets(tickets);
      });
    });
    container.querySelectorAll('[data-cancel-del]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        pendingDeleteId = null;
        renderTickets(tickets);
      });
    });
    container.querySelectorAll('[data-confirm-del]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-confirm-del');
        pendingDeleteId = null;
        fetch('/api/support/tickets/' + id, {
          method: 'DELETE',
          credentials: 'same-origin',
          headers: { 'X-CSRF-Token': UI.csrfToken() }
        }).then(function () {
          loadTickets();
          UI.notify('Support ticket deleted.');
        });
      });
    });
  }

  document.getElementById('support-form').addEventListener('submit', function (e) {
    e.preventDefault();
    if (!validateSubject() || !validateMessage()) return;

    submitBtn.disabled = true;
    fetch('/api/support/tickets', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': UI.csrfToken() },
      body: JSON.stringify({
        category: document.getElementById('sup-category').value,
        subject: subjectInput.value.trim(),
        message: messageInput.value.trim()
      })
    }).then(function (r) {
      submitBtn.disabled = false;
      if (!r.ok) return r.json().then(function (d) { throw new Error(d.error || 'Submit failed'); });
      subjectInput.value = '';
      messageInput.value = '';
      loadTickets();
      UI.notify('Support ticket submitted.');
    }).catch(function (err) {
      submitBtn.disabled = false;
      msgErr.textContent = err.message;
    });
  });

  loadTickets();
})();
