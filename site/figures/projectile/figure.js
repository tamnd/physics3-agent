/* A ball thrown at V m/s at the angle theta above the ground, with no air drag. Its path is the parabola
   x = v t cos theta, y = v t sin theta - g t^2 / 2, with the range R = v^2 sin(2 theta) / g, the height
   H = v^2 sin^2(theta) / (2 g) and the time of flight t = 2 v sin(theta) / g. The angle 90 - theta gives the same
   range, and the figure draws that path dashed. projectile_svg and projectile_state in site/gen.py draw and compute
   the same; tests/test_interactive.py compares them. */
phbFigure("projectile", (function () {
  var V = 20, G = 9.81, X0 = 34, Y0 = 172, S = 6, W = 300, H = 200, STEPS = 60;

  function path(deg, f2) {
    var th = deg * Math.PI / 180, tf = 2 * V * Math.sin(th) / G, pts = [];
    for (var i = 0; i <= STEPS; i++) {
      var t = tf * i / STEPS;
      var x = V * t * Math.cos(th);
      var y = Math.max(0, V * t * Math.sin(th) - G * t * t / 2);
      pts.push(f2(X0 + x * S) + "," + f2(Y0 - y * S));
    }
    return pts.join(" ");
  }

  function frame() {
    var out = [
      '<line class="axis" x1="' + (X0 - 6) + '" y1="' + Y0 + '" x2="' + (W - 6) + '" y2="' + Y0 + '"/>',
      '<line class="axis" x1="' + X0 + '" y1="' + (Y0 + 6) + '" x2="' + X0 + '" y2="' + (Y0 - 25 * S) + '"/>',
    ];
    [10, 20, 30, 40].forEach(function (m) {
      var x = X0 + m * S;
      out.push('<line class="tick" x1="' + x + '" y1="' + Y0 + '" x2="' + x + '" y2="' + (Y0 + 4) + '"/>');
      out.push('<text class="num" x="' + x + '" y="' + (Y0 + 16) + '" text-anchor="middle">' + m + "</text>");
    });
    [10, 20].forEach(function (m) {
      var y = Y0 - m * S;
      out.push('<line class="tick" x1="' + (X0 - 4) + '" y1="' + y + '" x2="' + X0 + '" y2="' + y + '"/>');
      out.push('<text class="num" x="' + (X0 - 7) + '" y="' + (y + 4) + '" text-anchor="end">' + m + "</text>");
    });
    out.push('<text class="num" x="' + (W - 8) + '" y="' + (Y0 - 6) + '" text-anchor="end">' +
      '<tspan class="it">x</tspan> (m)</text>');
    out.push('<text class="num" x="' + (X0 + 6) + '" y="' + (Y0 - 25 * S + 8) + '" text-anchor="start">' +
      '<tspan class="it">y</tspan> (m)</text>');
    return out.join("");
  }

  return {
    view: "0 0 " + W + " " + H,
    model: function (v) {
      var deg = v.deg, th = deg * Math.PI / 180;
      return { deg: deg, R: V * V * Math.sin(2 * th) / G, H: Math.pow(V * Math.sin(th), 2) / (2 * G),
        t: 2 * V * Math.sin(th) / G, alt: 90 - deg, say: deg === 45 ? "best" : "same" };
    },
    draw: function (v, m, t) {
      var th = m.deg * Math.PI / 180, out = [frame()];
      if (m.deg !== 45) out.push('<polyline class="alt" points="' + path(90 - m.deg, t.f2) + '"/>');
      out.push('<polyline class="path" points="' + path(m.deg, t.f2) + '"/>');
      out.push('<line class="vel" x1="' + X0 + '" y1="' + Y0 + '" x2="' + t.f2(X0 + 30 * Math.cos(th)) + '" y2="' +
        t.f2(Y0 - 30 * Math.sin(th)) + '"/>');
      out.push('<circle class="ball" cx="' + X0 + '" cy="' + Y0 + '" r="3"/>');
      return out.join("");
    },
  };
})());
