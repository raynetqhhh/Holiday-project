/* Study Planner – main.js */

// ---- Auto-dismiss flash messages ----
(function () {
  var alerts = document.querySelectorAll('.alert');
  alerts.forEach(function (el) {
    setTimeout(function () {
      el.style.transition = 'opacity .4s';
      el.style.opacity = '0';
      setTimeout(function () { el.remove(); }, 400);
    }, 4000);
  });
})();

// ---- Mobile nav toggle ----
(function () {
  var toggle = document.getElementById('navToggle');
  var links  = document.getElementById('navLinks');
  if (toggle && links) {
    toggle.addEventListener('click', function () {
      links.classList.toggle('open');
    });
  }
})();

// ---- Notification bell ----
(function () {
  var bell     = document.getElementById('notif-bell');
  var dropdown = document.getElementById('notifDropdown');
  if (!bell || !dropdown) return;

  function fetchNotifications() {
    fetch('/api/notifications')
      .then(function (r) { return r.json(); })
      .then(function (data) {
        var overdue  = data.overdue  || [];
        var upcoming = data.upcoming || [];
        var total = overdue.length + upcoming.length;

        var badge = document.getElementById('notifCount');
        if (total > 0) {
          badge.textContent = total;
          badge.style.display = 'inline';
        } else {
          badge.style.display = 'none';
        }

        var body = document.getElementById('notifBody');
        var html = '';

        if (overdue.length) {
          html += '<div class="notif-section-title">🚨 Overdue</div>';
          overdue.forEach(function (n) {
            html += '<div class="notif-item notif-overdue">' +
                    '<strong>' + escHtml(n.title) + '</strong><br>' +
                    '<small>' + escHtml(n.subject) + ' &mdash; due ' + escHtml(n.due_date) + '</small>' +
                    '</div>';
          });
        }

        if (upcoming.length) {
          html += '<div class="notif-section-title">⏰ Due Soon</div>';
          upcoming.forEach(function (n) {
            html += '<div class="notif-item notif-soon">' +
                    '<strong>' + escHtml(n.title) + '</strong><br>' +
                    '<small>' + escHtml(n.subject) + ' &mdash; due ' + escHtml(n.due_date) + '</small>' +
                    '</div>';
          });
        }

        if (!html) {
          html = '<p class="notif-empty">All caught up! 🎉</p>';
        }

        body.innerHTML = html;
      })
      .catch(function () {
        document.getElementById('notifBody').innerHTML = '<p class="notif-empty">Unable to load notifications.</p>';
      });
  }

  bell.addEventListener('click', function (e) {
    e.stopPropagation();
    var open = dropdown.style.display !== 'none';
    dropdown.style.display = open ? 'none' : 'block';
    if (!open) fetchNotifications();
  });

  document.addEventListener('click', function () {
    if (dropdown) dropdown.style.display = 'none';
  });

  dropdown.addEventListener('click', function (e) { e.stopPropagation(); });

  // Poll every 60 seconds
  fetchNotifications();
  setInterval(fetchNotifications, 60000);
})();

// ---- Helper: escape HTML ----
function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
