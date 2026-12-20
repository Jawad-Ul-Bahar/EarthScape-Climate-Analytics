(function (global) {
  var SVG_NS = 'http://www.w3.org/2000/svg';
  var registry = [];

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  function createSvgEl(tag, attrs) {
    var el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        el.setAttribute(k, attrs[k]);
      });
    }
    return el;
  }

  function registerDraw(container, fn) {
    registry = registry.filter(function (item) {
      return item.container !== container;
    });
    registry.push({ container: container, fn: fn });
    fn();
  }

  function setupContainer(container) {
    container.innerHTML = '';
    var width = Math.max(300, container.clientWidth || 540);
    var tooltip = document.createElement('div');
    tooltip.className = 'chart-tooltip';
    container.appendChild(tooltip);
    return { width: width, tooltip: tooltip };
  }

  function showTooltip(container, tooltip, clientX, clientY, text) {
    var rect = container.getBoundingClientRect();
    tooltip.textContent = text;
    tooltip.style.display = 'block';
    var left = clientX - rect.left + 10;
    var top = clientY - rect.top - 24;
    if (left + tooltip.offsetWidth > rect.width - 8) {
      left = Math.max(4, clientX - rect.left - tooltip.offsetWidth - 10);
    }
    if (top < 4) top = 4;
    tooltip.style.left = left + 'px';
    tooltip.style.top = top + 'px';
  }

  function hideTooltip(tooltip) {
    tooltip.style.display = 'none';
  }

  function appendLegend(container, items) {
    if (!items || items.length <= 1) return;
    var legend = document.createElement('div');
    legend.className = 'chart-legend';
    items.forEach(function (item) {
      var span = document.createElement('span');
      span.className = 'legend-item';
      var swatch = document.createElement('span');
      swatch.className = 'legend-swatch';
      swatch.style.backgroundColor = cssVar(item.colorVar || '--series-1');
      var text = document.createTextNode(item.label || item.name);
      span.appendChild(swatch);
      span.appendChild(text);
      legend.appendChild(span);
    });
    container.appendChild(legend);
  }

  function drawLineChart(container, seriesList, options) {
    options = options || {};
    registerDraw(container, function () {
      var setup = setupContainer(container);
      var width = setup.width;
      var height = options.height || 250;
      var pad = { top: 16, right: 16, bottom: options.xLabel ? 42 : 28, left: options.yLabel ? 64 : 48 };
      var plotW = width - pad.left - pad.right;
      var plotH = height - pad.top - pad.bottom;

      var allPoints = [];
      seriesList.forEach(function (s) {
        s.points.forEach(function (p) { allPoints.push(p); });
      });

      if (allPoints.length === 0) {
        container.innerHTML = '<div class="empty-state">No data for the selected filter. Reset filters to view all years.</div>';
        return;
      }

      var minX = Math.min.apply(null, allPoints.map(function (p) { return p.x; }));
      var maxX = Math.max.apply(null, allPoints.map(function (p) { return p.x; }));
      var minY = Math.min.apply(null, allPoints.map(function (p) { return p.y; }));
      var maxY = Math.max.apply(null, allPoints.map(function (p) { return p.y; }));

      var yPad = (maxY - minY) * 0.12 || 1;
      minY = minY - yPad;
      maxY = maxY + yPad;
      if (minX === maxX) { minX -= 1; maxX += 1; }

      function sx(x) { return pad.left + ((x - minX) / (maxX - minX)) * plotW; }
      function sy(y) { return pad.top + plotH - ((y - minY) / (maxY - minY)) * plotH; }

      var svg = createSvgEl('svg', { viewBox: '0 0 ' + width + ' ' + height });
      var lineCol = cssVar('--line');
      var mutedCol = cssVar('--muted');
      var monoFont = cssVar('--font-mono');
      var sansFont = cssVar('--font-sans');

      var yTicks = 4;
      for (var i = 0; i <= yTicks; i++) {
        var val = minY + (i / yTicks) * (maxY - minY);
        var yPos = sy(val);
        svg.appendChild(createSvgEl('line', {
          x1: pad.left, y1: yPos, x2: width - pad.right, y2: yPos,
          stroke: lineCol, 'stroke-width': 1
        }));
        var lbl = createSvgEl('text', {
          x: pad.left - 6, y: yPos + 4,
          'text-anchor': 'end', fill: mutedCol, 'font-size': 11, 'font-family': monoFont
        });
        lbl.textContent = options.formatY ? options.formatY(val) : val.toFixed(1);
        svg.appendChild(lbl);
      }

      var xTickStep = Math.max(1, Math.ceil((maxX - minX) / 6));
      for (var xv = Math.ceil(minX); xv <= Math.floor(maxX); xv += xTickStep) {
        var xPos = sx(xv);
        var xLbl = createSvgEl('text', {
          x: xPos, y: height - (options.xLabel ? 22 : 8),
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': monoFont
        });
        xLbl.textContent = options.formatX ? options.formatX(xv) : String(xv);
        svg.appendChild(xLbl);
      }

      if (options.xLabel) {
        var xTitle = createSvgEl('text', {
          x: pad.left + plotW / 2, y: height - 4,
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': sansFont
        });
        xTitle.textContent = options.xLabel;
        svg.appendChild(xTitle);
      }

      if (options.yLabel) {
        var yTitle = createSvgEl('text', {
          x: 14, y: pad.top + plotH / 2,
          transform: 'rotate(-90 14 ' + (pad.top + plotH / 2) + ')',
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': sansFont
        });
        yTitle.textContent = options.yLabel;
        svg.appendChild(yTitle);
      }

      seriesList.forEach(function (s) {
        var strokeCol = cssVar(s.colorVar || '--series-1');
        var d = s.points.map(function (p, idx) {
          return (idx === 0 ? 'M' : 'L') + sx(p.x).toFixed(1) + ' ' + sy(p.y).toFixed(1);
        }).join(' ');
        var pathAttrs = {
          d: d, fill: 'none', stroke: strokeCol, 'stroke-width': s.dashed ? 1.5 : 1.8
        };
        if (s.dashed) pathAttrs['stroke-dasharray'] = '4 3';
        svg.appendChild(createSvgEl('path', pathAttrs));

        if (!s.dashed) {
          s.points.forEach(function (p) {
            var dot = createSvgEl('circle', {
              cx: sx(p.x).toFixed(1),
              cy: sy(p.y).toFixed(1),
              r: 3,
              fill: strokeCol
            });
            dot.addEventListener('mouseenter', function (e) {
              var yTxt = options.formatY ? options.formatY(p.y) : p.y.toFixed(1);
              showTooltip(container, setup.tooltip, e.clientX, e.clientY, (p.label || p.x) + ': ' + yTxt + (options.unit ? ' ' + options.unit : ''));
            });
            dot.addEventListener('mouseleave', function () { hideTooltip(setup.tooltip); });
            svg.appendChild(dot);
          });
        }
      });

      container.insertBefore(svg, setup.tooltip);
      appendLegend(container, seriesList);
    });
  }

  function drawHorizontalBarChart(container, items, options) {
    options = options || {};
    registerDraw(container, function () {
      var setup = setupContainer(container);
      var width = setup.width;
      if (!items || items.length === 0) {
        container.innerHTML = '<div class="empty-state">No data for the selected filter.</div>';
        return;
      }

      var rowH = 24;
      var pad = { top: 8, right: 56, bottom: options.xLabel ? 26 : 14, left: 94 };
      var height = pad.top + pad.bottom + items.length * rowH;
      var plotW = width - pad.left - pad.right;
      var maxVal = Math.max.apply(null, items.map(function (d) { return d.value; })) || 1;

      var svg = createSvgEl('svg', { viewBox: '0 0 ' + width + ' ' + height });
      var barCol = cssVar(options.colorVar || '--series-1');
      var inkCol = cssVar('--ink');
      var mutedCol = cssVar('--muted');
      var lineCol = cssVar('--line');
      var monoFont = cssVar('--font-mono');
      var sansFont = cssVar('--font-sans');

      svg.appendChild(createSvgEl('line', {
        x1: pad.left, y1: pad.top, x2: pad.left, y2: height - pad.bottom,
        stroke: lineCol, 'stroke-width': 1
      }));

      items.forEach(function (d, idx) {
        var y = pad.top + idx * rowH;
        var barW = Math.max(2, (d.value / maxVal) * plotW);

        var nameTxt = createSvgEl('text', {
          x: pad.left - 8, y: y + 15,
          'text-anchor': 'end', fill: inkCol, 'font-size': 12, 'font-family': sansFont
        });
        nameTxt.textContent = d.label;
        svg.appendChild(nameTxt);

        var rect = createSvgEl('rect', {
          x: pad.left, y: y + 5, width: barW.toFixed(1), height: 13,
          fill: barCol, rx: 1
        });
        rect.addEventListener('mouseenter', function (e) {
          var vTxt = options.formatVal ? options.formatVal(d.value) : d.value.toFixed(1);
          showTooltip(container, setup.tooltip, e.clientX, e.clientY, d.label + ': ' + vTxt);
        });
        rect.addEventListener('mouseleave', function () { hideTooltip(setup.tooltip); });
        svg.appendChild(rect);

        var valTxt = createSvgEl('text', {
          x: pad.left + barW + 6, y: y + 15,
          'text-anchor': 'start', fill: mutedCol, 'font-size': 11, 'font-family': monoFont
        });
        valTxt.textContent = options.formatVal ? options.formatVal(d.value) : d.value.toFixed(1);
        svg.appendChild(valTxt);
      });

      if (options.xLabel) {
        var xTitle = createSvgEl('text', {
          x: pad.left + plotW / 2, y: height - 4,
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': sansFont
        });
        xTitle.textContent = options.xLabel;
        svg.appendChild(xTitle);
      }

      container.insertBefore(svg, setup.tooltip);
    });
  }

  function drawStackedBarChart(container, items, seriesDefs, options) {
    options = options || {};
    registerDraw(container, function () {
      var setup = setupContainer(container);
      var width = setup.width;
      if (!items || items.length === 0) {
        container.innerHTML = '<div class="empty-state">No data for the selected filter.</div>';
        return;
      }

      var rowH = 24;
      var pad = { top: 8, right: 16, bottom: options.xLabel ? 26 : 12, left: 94 };
      var height = pad.top + pad.bottom + items.length * rowH;
      var plotW = width - pad.left - pad.right;

      var svg = createSvgEl('svg', { viewBox: '0 0 ' + width + ' ' + height });
      var inkCol = cssVar('--ink');
      var mutedCol = cssVar('--muted');
      var sansFont = cssVar('--font-sans');

      items.forEach(function (item, idx) {
        var y = pad.top + idx * rowH;
        var nameTxt = createSvgEl('text', {
          x: pad.left - 8, y: y + 15,
          'text-anchor': 'end', fill: inkCol, 'font-size': 12, 'font-family': sansFont
        });
        nameTxt.textContent = item.label;
        svg.appendChild(nameTxt);

        var total = 0;
        seriesDefs.forEach(function (s) { total += (item.values[s.key] || 0); });
        if (total === 0) total = 1;

        var curX = pad.left;
        seriesDefs.forEach(function (s) {
          var val = item.values[s.key] || 0;
          var w = (val / total) * plotW;
          if (w > 0) {
            var rect = createSvgEl('rect', {
              x: curX.toFixed(1), y: y + 5, width: w.toFixed(1), height: 13,
              fill: cssVar(s.colorVar)
            });
            rect.addEventListener('mouseenter', function (e) {
              var pct = ((val / total) * 100).toFixed(1) + ' percent';
              showTooltip(container, setup.tooltip, e.clientX, e.clientY, item.label + ' - ' + s.label + ': ' + pct);
            });
            rect.addEventListener('mouseleave', function () { hideTooltip(setup.tooltip); });
            svg.appendChild(rect);
            curX += w;
          }
        });
      });

      if (options.xLabel) {
        var xTitle = createSvgEl('text', {
          x: pad.left + plotW / 2, y: height - 4,
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': sansFont
        });
        xTitle.textContent = options.xLabel;
        svg.appendChild(xTitle);
      }

      container.insertBefore(svg, setup.tooltip);
      appendLegend(container, seriesDefs);
    });
  }

  function drawScatterChart(container, points, options) {
    options = options || {};
    registerDraw(container, function () {
      var setup = setupContainer(container);
      var width = setup.width;
      var height = options.height || 290;
      var pad = { top: 16, right: 20, bottom: options.xLabel ? 44 : 34, left: options.yLabel ? 64 : 52 };
      var plotW = width - pad.left - pad.right;
      var plotH = height - pad.top - pad.bottom;

      if (!points || points.length === 0) {
        container.innerHTML = '<div class="empty-state">No points available for the selected filter.</div>';
        return;
      }

      var minX = Math.min.apply(null, points.map(function (p) { return p.x; }));
      var maxX = Math.max.apply(null, points.map(function (p) { return p.x; }));
      var minY = Math.min.apply(null, points.map(function (p) { return p.y; }));
      var maxY = Math.max.apply(null, points.map(function (p) { return p.y; }));

      var xPad = (maxX - minX) * 0.08 || 1;
      var yPad = (maxY - minY) * 0.08 || 1;
      minX -= xPad; maxX += xPad;
      minY -= yPad; maxY += yPad;

      function sx(x) { return pad.left + ((x - minX) / (maxX - minX)) * plotW; }
      function sy(y) { return pad.top + plotH - ((y - minY) / (maxY - minY)) * plotH; }

      var svg = createSvgEl('svg', { viewBox: '0 0 ' + width + ' ' + height });
      var lineCol = cssVar('--line');
      var mutedCol = cssVar('--muted');
      var dotCol = cssVar('--series-1');
      var monoFont = cssVar('--font-mono');
      var sansFont = cssVar('--font-sans');

      for (var i = 0; i <= 4; i++) {
        var yVal = minY + (i / 4) * (maxY - minY);
        var yPos = sy(yVal);
        svg.appendChild(createSvgEl('line', {
          x1: pad.left, y1: yPos, x2: width - pad.right, y2: yPos,
          stroke: lineCol, 'stroke-width': 1
        }));
        var yLbl = createSvgEl('text', {
          x: pad.left - 6, y: yPos + 4,
          'text-anchor': 'end', fill: mutedCol, 'font-size': 11, 'font-family': monoFont
        });
        yLbl.textContent = yVal.toFixed(1);
        svg.appendChild(yLbl);
      }

      for (var j = 0; j <= 4; j++) {
        var xVal = minX + (j / 4) * (maxX - minX);
        var xPos = sx(xVal);
        svg.appendChild(createSvgEl('line', {
          x1: xPos, y1: pad.top, x2: xPos, y2: height - pad.bottom,
          stroke: lineCol, 'stroke-width': 1
        }));
        var xLbl = createSvgEl('text', {
          x: xPos, y: height - (options.xLabel ? 22 : 10),
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': monoFont
        });
        xLbl.textContent = xVal.toFixed(1);
        svg.appendChild(xLbl);
      }

      if (options.xLabel) {
        var xTitle = createSvgEl('text', {
          x: pad.left + plotW / 2, y: height - 4,
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': sansFont
        });
        xTitle.textContent = options.xLabel;
        svg.appendChild(xTitle);
      }

      if (options.yLabel) {
        var yTitle = createSvgEl('text', {
          x: 14, y: pad.top + plotH / 2,
          transform: 'rotate(-90 14 ' + (pad.top + plotH / 2) + ')',
          'text-anchor': 'middle', fill: mutedCol, 'font-size': 11, 'font-family': sansFont
        });
        yTitle.textContent = options.yLabel;
        svg.appendChild(yTitle);
      }

      points.forEach(function (p) {
        var circle = createSvgEl('circle', {
          cx: sx(p.x).toFixed(1),
          cy: sy(p.y).toFixed(1),
          r: 3.5,
          fill: dotCol,
          'fill-opacity': 0.78
        });
        circle.addEventListener('mouseenter', function (e) {
          showTooltip(container, setup.tooltip, e.clientX, e.clientY, p.label + ' (' + p.x.toFixed(1) + ', ' + p.y.toFixed(1) + ')');
        });
        circle.addEventListener('mouseleave', function () { hideTooltip(setup.tooltip); });
        svg.appendChild(circle);
      });

      container.insertBefore(svg, setup.tooltip);
    });
  }

  window.addEventListener('earthscape:themechange', function () {
    registry.forEach(function (item) { item.fn(); });
  });

  var resizeTimer = null;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      registry.forEach(function (item) { item.fn(); });
    }, 100);
  });

  global.Charts = {
    drawLineChart: drawLineChart,
    drawHorizontalBarChart: drawHorizontalBarChart,
    drawStackedBarChart: drawStackedBarChart,
    drawScatterChart: drawScatterChart
  };
})(window);
