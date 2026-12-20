(function (global) {
  var cachePromise = null;

  function _updateChrome(data) {
    var footer = document.querySelector('.page-footer');
    var coverage = document.getElementById('page-coverage');
    if (data && !data.empty && data.meta) {
      if (footer) {
        footer.textContent = 'Data loaded ' + (data.meta.loaded_at || 'unknown') + ', source ' + (data.meta.source || 'mongodb') + '.';
      }
      if (coverage) {
        var total = Number(data.meta.total_records || 0).toLocaleString();
        coverage.textContent = total + ' records | ' + (data.meta.date_start || '') + ' to ' + (data.meta.date_end || '');
      }
    } else if (data && data.empty && footer) {
      footer.textContent = 'No data loaded. Run: uv run python scripts/load_summary.py';
    }
  }

  function load() {
    if (!cachePromise) {
      cachePromise = fetch('/api/dataset', { credentials: 'same-origin' }).then(function (res) {
        if (res.status === 401) {
          window.location.href = '/login';
          throw new Error('Authentication required');
        }
        if (!res.ok) {
          throw new Error('Failed to load dataset from API');
        }
        return res.json().then(function (data) {
          _updateChrome(data);
          if (data.empty) {
            throw new Error(data.message || 'No data loaded. Run: uv run python scripts/load_summary.py');
          }
          return data;
        });
      });
    }
    return cachePromise;
  }

  function reload() {
    cachePromise = null;
    return load();
  }

  function linearRegression(points) {
    var n = points.length;
    if (n < 2) {
      return { slope: 0, intercept: n === 1 ? points[0].y : 0 };
    }
    var sumX = 0;
    var sumY = 0;
    var sumXY = 0;
    var sumXX = 0;
    for (var i = 0; i < n; i++) {
      sumX += points[i].x;
      sumY += points[i].y;
      sumXY += points[i].x * points[i].y;
      sumXX += points[i].x * points[i].x;
    }
    var denom = n * sumXX - sumX * sumX;
    if (denom === 0) {
      return { slope: 0, intercept: sumY / n };
    }
    var slope = (n * sumXY - sumX * sumY) / denom;
    var intercept = (sumY - slope * sumX) / n;
    return { slope: slope, intercept: intercept };
  }

  function pearsonCorrelation(xs, ys) {
    var n = xs.length;
    if (n === 0 || n !== ys.length) return 0;
    var sumX = 0;
    var sumY = 0;
    for (var i = 0; i < n; i++) {
      sumX += xs[i];
      sumY += ys[i];
    }
    var meanX = sumX / n;
    var meanY = sumY / n;
    var num = 0;
    var denX = 0;
    var denY = 0;
    for (var j = 0; j < n; j++) {
      var dx = xs[j] - meanX;
      var dy = ys[j] - meanY;
      num += dx * dy;
      denX += dx * dx;
      denY += dy * dy;
    }
    var den = Math.sqrt(denX * denY);
    return den === 0 ? 0 : num / den;
  }

  function getStorageList(key) {
    try {
      var raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : [];
    } catch (e) {
      return [];
    }
  }

  function setStorageList(key, items) {
    localStorage.setItem(key, JSON.stringify(items));
  }

  global.DataStore = {
    load: load,
    reload: reload,
    linearRegression: linearRegression,
    pearsonCorrelation: pearsonCorrelation,
    getStorageList: getStorageList,
    setStorageList: setStorageList
  };
})(window);
