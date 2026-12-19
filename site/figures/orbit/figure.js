/* The orbit of a planet launched at the distance r0 from the Sun with the speed k v_c, at a right angle to the line
   to the Sun. With GM = 1 and r0 = 1 the orbit is the conic r(theta) = k^2 / (1 + (k^2 - 1) cos theta), with the
   eccentricity e = |k^2 - 1|. For k < sqrt(2) it is an ellipse with the semi-major axis a = 1 / (2 - k^2) and the
   period T = a^(3/2) in units of the period of the circular orbit; for k >= sqrt(2) the planet escapes.
   orbit_svg and orbit_state in site/gen.py draw and compute the same; tests/test_interactive.py compares them. */
phbFigure("orbit", (function () {
  var SX = 210, SY = 120, U = 40, W = 300, H = 240, STEPS = 360, MAX = 12;

  function path(k, f2) {
    var k2 = k * k, out = [], pen = false;
    for (var i = 0; i <= STEPS; i++) {
      var t = 2 * Math.PI * i / STEPS;
      var d = 1 + (k2 - 1) * Math.cos(t);
      var r = d > 1e-9 ? k2 / d : Infinity;
      if (r > MAX) { pen = false; continue; }
      out.push((pen ? "L" : "M") + f2(SX + r * Math.cos(t) * U) + "," + f2(SY - r * Math.sin(t) * U));
      pen = true;
    }
    return out.join(" ");
  }

  function arrow(k, f2) {
    var x = SX + U, y0 = SY, y1 = SY - 34 * k, head = 6;
    return '<line class="vel" x1="' + f2(x) + '" y1="' + f2(y0) + '" x2="' + f2(x) + '" y2="' + f2(y1 + head) + '"/>' +
      '<polygon class="vel head" points="' + f2(x) + "," + f2(y1) + " " + f2(x - 3.5) + "," + f2(y1 + head + 1) +
      " " + f2(x + 3.5) + "," + f2(y1 + head + 1) + '"/>';
  }

  return {
    view: "0 0 " + W + " " + H,
    model: function (v) {
      var k = v.k100 / 100, k2 = k * k, e = Math.abs(k2 - 1);
      var a = k2 < 2 ? 1 / (2 - k2) : null;
      return { k: k, e: e, a: a, T: a === null ? null : Math.pow(a, 1.5),
        say: e < 1e-9 ? "circle" : a !== null ? "closed" : "open" };
    },
    draw: function (v, m, t) {
      return '<rect class="bg" x="0" y="0" width="' + W + '" height="' + H + '"/>' +
        '<line class="axis" x1="0" y1="' + SY + '" x2="' + W + '" y2="' + SY + '"/>' +
        '<circle class="ref" cx="' + SX + '" cy="' + SY + '" r="' + U + '"/>' +
        '<path class="path" d="' + path(m.k, t.f2) + '"/>' + arrow(m.k, t.f2) +
        '<circle class="sun" cx="' + SX + '" cy="' + SY + '" r="7"/>' +
        '<circle class="planet" cx="' + (SX + U) + '" cy="' + SY + '" r="3.6"/>' +
        '<text class="lab" x="' + SX + '" y="' + (SY + 22) + '" text-anchor="middle">' +
        (t.lang === "vi" ? "Mặt Trời" : "Sun") + "</text>" +
        '<text class="lab vel" x="' + (SX + U + 8) + '" y="' + (SY - 14) + '" text-anchor="start">' +
        '<tspan class="it">v</tspan></text>' +
        '<text class="lab" x="' + (SX + U / 2) + '" y="' + (SY + 14) + '" text-anchor="middle">' +
        '<tspan class="it">r</tspan><tspan class="sub" dy="0.35em">0</tspan></text>';
    },
  };
})());
