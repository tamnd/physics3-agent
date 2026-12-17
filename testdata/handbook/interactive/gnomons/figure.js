/* The square of n by n dots, cut into the gnomons 1, 3, 5, ..., 2n - 1: the gnomon k holds the dots (i, j) with
   max(i, j) = k - 1, the odd ones in the accent colour. figs/Z0/z0-gnomons.py draws the still picture for n = 4. */
phbFigure("gnomons", {
  view: "0 0 200 200",
  model: function (v) {
    return { n: v.n, last: 2 * v.n - 1, sum: v.n * v.n, say: "square" };
  },
  draw: function (v, m, t) {
    var n = m.n, step = 180 / Math.max(n, 4), r = step * 0.2, out = [];
    function x(i) { return 10 + step * (i + 0.5); }
    function y(j) { return 190 - step * (j + 0.5); }
    for (var k = 1; k <= n; k++) {
      var cls = k % 2 ? "dot-a" : "dot";
      for (var i = 0; i < k; i++) {
        out.push('<circle class="' + cls + '" cx="' + t.f2(x(i)) + '" cy="' + t.f2(y(k - 1)) + '" r="' + t.f2(r) + '"/>');
        if (i < k - 1) {
          out.push('<circle class="' + cls + '" cx="' + t.f2(x(k - 1)) + '" cy="' + t.f2(y(i)) + '" r="' + t.f2(r) + '"/>');
        }
      }
      var a = 10 + step * k;
      out.push('<polyline class="muted" points="' + t.f2(a) + ",190 " + t.f2(a) + "," + t.f2(200 - a) + " 10," +
        t.f2(200 - a) + '"/>');
    }
    return out.join("");
  },
});
