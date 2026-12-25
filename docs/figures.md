# Figures

A figure of Physics 3.0 is a Python program in `figs/<code>/` of the handbook. `phb figs` runs the program and writes the picture beside it, so a reader of the repository sees the picture and the code that drew it in the same folder. This page gives the rules of a good figure, the library that helps to keep them, how the pictures are traced back to their programs, and how to start. The gallery of every helper, with its program, is [figures/gallery.md](figures/gallery.md).

The library is the package `phb.figlib` of this repository. The plan of the handbook (docs/plan/10_figures.md) calls it `physics3fig`; it is the same thing, kept inside `phb` so that one `uv` environment and one version pin serve the tool and the figures.

## How a writer starts

1. Put a file in `figs/<code>/` of the handbook, for example `figs/S1/s1-counting.py`. A helper shared by the programs of a folder goes in a file whose name starts with `_`, such as `figs/S1/_s1.py`.
2. Write the first line of the docstring as the place where the figure is used: `"""S1, Chapter 1, fig:tally-cars."""`.
3. Register each figure with `@figure`, and draw on the canvas that the function gets:

```python
"""S1, Chapter 1, fig:tally-cars. Eight cars go past; each car gets one tally mark."""

from phb.figlib import FULL, figure
from phb.figlib import school as s


@figure("s1-tally-cars", size=(FULL, 1.75), panels=2, ratios=(2.3, 1))
def tally_cars(cars, marks):
    s.kid(cars)
    s.kid(marks)
    ...
    s.tally(marks, 8, h=1.5)
    cars.caption = "the cars"
    marks.caption = "the marks"
```

4. Use the figure in the text with `::: figure fig:tally-cars {fig=s1-tally-cars width=1}`.
5. Run `phb figs --volume S1`. It draws the figure into `.cache/figs/S1/` for the build, and writes `figs/S1/s1-tally-cars.svg` beside the program.
6. Look at the SVG. Then run `phb check --volume S1` and commit the program and the SVG together.

The width in the text is a fraction of the text block, and `\phbfig` makes a figure smaller only when it is wider than that fraction. A figure drawn at its print size (the size of `@figure`) wants `width=1`; a smaller width makes the figure smaller than drawn, and its labels too.

## The rules of a good figure

- One idea. The figure shows what its caption says, and no more. A second idea is a second panel or a second figure.
- Data from computation. The program computes the points, the meeting sets and the counts, and checks them with `assert`, so the figure and the text agree. The kits do this for their own drawings: `planes_meet` finds the kind of the meeting set from the ranks in exact fractions, and `row_reduction` takes its steps from `rref_steps`.
- One accent. The main object is in the accent, the rust red A1381B of the site (`accent` in a program). The rest is ink, grey (`muted`) and `light`. A figure uses the accent or the series colours, not both; `make` stops with an error when a figure uses both.
- Light fills. A region is a tint of a colour (`tint("accent", 0.85)`), never a new colour.
- Colour is not the only carrier of meaning. Two series differ also by a dash, a marker or a label next to them.
- Labels next to what they name, at 9 pt (tick labels at 8 pt). These are also the least sizes: a label that asks for a smaller size (`footnotesize`, `scriptsize`) gets 9 pt, and a number on a tick (`tick=True`, as the axes and the number lines give) gets at least 8 pt. The words of a grey label are in `mutedtext` 4B5563, a darker grey than grey lines. A `\frac` in a label is set at the size of the label (as `\dfrac`), not at the small size of a fraction in a line; a number on a tick keeps the small fraction, and `\tfrac` asks for it. Draw a figure at its print size and use it with `width=1`, because a smaller width makes the labels smaller than these sizes: the PDF sets a picture that is wider than `width=` times the text block (5.35 in) at that width. `phb check` faults on such a block when its labels print under 8.9 pt, or when the tick numbers of a picture with no other text print under 7.9 pt (F007), with the size in print. The widest picture for a block of `width=w` is w times 5.35 in, less the 2 pt border on each side: `FULL` (5.3 in) for `width=1`, `WIDE` (4.25 in) for the default 0.8, `HALF` (2.6 in) for 0.5. A label outside the frame makes the picture wider, and so does a longer Vietnamese label. The school kit (`kid`) sets labels at 12 pt or 10 pt for young readers. No legend when a direct label fits.
- No words in the picture that the caption or the text says. A figure in panels has a short caption under each panel, and the letters (a), (b), (c) come by themselves.
- Sizes at print size, in inches. The text block is 5.35 in wide. Use `FULL` (5.3), `WIDE` (4.25), `HALF` (2.6) or `MARGIN` (1.5) for the width, and at most 3.6 in for the height. `@figure` refuses a larger size.
- Space with care. A figure in space has a view in which no plane is seen edge on (`best_view`), and its surfaces are drawn in depth order. Panels of one figure in space use the same camera and the same box, so that the eye sees what changes from panel to panel; choose the view that shows that change.
- Alt text. `@figure(..., alt="...")` gives the text for readers who cannot see the picture. It goes into the record of the picture.

## The library in short

`from phb.figlib import figure, FULL, WIDE, HALF, MARGIN, Canvas, picture, render, tint`

`@figure(name, size=(w, h), panels=1, cols=None, ratios=None, share=True, view=None, target=(0, 0, 0), aspect="equal", backend="tikz", alt="")` registers a figure. One module can register several figures. The function gets one `Canvas` for each panel; with `view=(azimuth, elevation)` the canvases have a camera for figures in space. With `share=True` the panels have one scale; `ratios` gives the relative widths of the columns. With `backend="mpl"` the function gets a matplotlib `Figure` in the style of the book (`phb.figlib.mpl`).

The canvas (`phb.figlib.tikz.Canvas`) works in the units of the drawing and fits them to the size of the figure. It writes TikZ in layers, so that fills are under lines and labels are on top, and it places each label where it is clear of the lines, the points and the other labels.

| Group | Methods |
| --- | --- |
| Lines | `segment`, `helper` (dashed grey), `construction`, `line` (cut to the window), `polyline`, `curve`, `function`, `path` |
| Shapes | `polygon`, `region` (a light tint), `circle`, `arc`, `rounded_rect` |
| Arrows and points | `arrow`, `vector`, `point`, `points` |
| Text | `label` (pos `auto`, a direction name or an angle), `text` |
| Marks | `angle`, `right_angle`, `brace`, `tick`, `equal_marks` |
| Frames | `axes` (nice ticks, grid, arrows), `grid`, `number_line`, `view` (a window that clips) |
| Space | `polygon3`, `segment3`, `arrow3`, `axes3`; points in space go through the camera, and polygons and segments are drawn in depth order (a BSP tree); a segment on a polygon, as the line where two planes meet, is drawn over the polygons it touches |
| Panels | `caption`; `render(canvases, width, height, cols, ratios)` puts panels in rows with (a), (b), (c) |

Other modules:

- `style`: the palette (`ink` 1F2328, `muted` 6B7280, `mutedtext` 4B5563 for the words of grey labels, `light` C9CED6, the accent A1381B, also named `rust`, which is the accent of the site in light mode (`ACCENT_DARK` F2A07F is the accent in dark mode, for a dark variant that phb does not draw yet), the series 1D4ED8, B45309, 0D9488, 86198F, BE123C in this order), the line widths (`CURVE` 1.2 pt, `VECTOR` 0.8, `AXIS` 0.5, `CTRL` 0.5, `CONSTR` 0.4, `GRID` 0.4), the sizes, `tint` and `shade`, and `check_series`, which checks the contrast with white and the distance of the series for protanopia, deuteranopia and tritanopia. The fourth series colour of the plan, 7C3AED, is too near 1D4ED8 for deuteranopia; 86198F passes.
- `geom`: lines, angles, clipping, planes and their meeting sets, exact ranks and Gauss-Jordan steps in fractions, nice ticks and sampling of functions.
- `space`: `Camera(azimuth, elevation, target)`, depth order, `box_edges` and `best_view(normals)`.
- `school`: `kid`, counters and `dots`, `die`, `ten_frame`, `tally`, `base_ten`, `number_track` and `jumps`, `hundred_square`, `bar` and `compare_bars`, `balance`, `machine` and `machine_box`, `array`, `fraction_strip`, `fraction_circle`, `coordinate_grid`, and the icons `car`, `road`, `apple` and `coin`. Each one takes numbers and draws from them.
- `linalg`: `parallelogram`, `lattice`, `combination`, `unit_square` (the image of the unit square and its area), `planes_meet` (three planes in depth order, cut to a box, each in its own light tint and with its own outline through `edges`, the meeting set in the accent), `row_reduction` and `complex_plane`.
- `physics`: the physics kit, described below.
- `mpl`: `setup`, `new`, `save` and `accent` for matplotlib, with the fonts of the book and output that is the same at each run.

The old forms of a program still work: a module with a function `tikz()` that gives back the body of a TikZ picture, or with `draw(base)` that writes `base.pdf` and `base.svg` (or `base.png`) itself. `picture(canvas, w, h)` gives the TikZ of a canvas for a `tikz()` function.

## The physics kit

`from phb.figlib import physics as ph`

Each helper draws on a canvas in the units of the drawing and computes what it draws from its numbers: the tangent points of a rope on a pulley, the field lines by integration of the field, the fit by weighted least squares, the orbit from `a` and `e`. The main object is in the accent; the set-up is in ink and grey. Labels are math, as `"m g"`; a label with words goes through the file of labels of the figure, so no helper draws a word by itself. The gallery shows each group with its program.

| Group | Helpers |
| --- | --- |
| Vectors | `force` (a thick arrow in the accent, gives the tip; `kind="weight"` and the other keys of `FORCES` give each kind of force its own series colour, as M1 does), `components` (the two components along a tilted axis, with dashed helper lines), `tip_to_tail` (gives the sum), `dimension` (a length with a label), `coord_axes` (small x and y axes at any angle) |
| Bodies | `block`, `ball`, `particle`, `cart` (a body on two wheels, at any angle, gives a `Body`), `person` (a stick person, gives the hand), `cm_mark` (the sign of a centre of mass), `free_body(c, [(v, label), ...], body="point"\|"block"\|"ball", net=...)` (gives the net force; draws it dashed when `net` is a label) |
| Set-ups | `surface`, `ground`, `ceiling`, `wall`, `spring` (gives its length), `pulley`, `rope`, `rope_over` (a rope over a pulley on its tangent points, gives the length of the rope), `incline` (gives a `Slope`), `block_on` (a block that sits on a slope) |
| Fields | `field_at`, `potential_at`, `charge` (+ in the accent, - in ink), `field_lines` (lines from the positive charges, with arrows, integrated with RK4), `contour`, `equipotentials` (dashed grey) |
| Circuits | `wire`, `junction`, `resistor` (zigzag, or a box with `iec=True`), `capacitor`, `inductor`, `battery` (the long plate is +), `switch`, `meter` (V, A, or any letter), `lamp`, `current` (an arrow on a wire) |
| Plots | `quantity("t", "s")` gives `t\;(\mathrm{s})`, `plot_frame` (axes with ticks, units and a light grid), `Frame(c, xr, yr, box)` (a plot in a box of a drawing, beside a set-up or another plot, with `axes`, `curve`, `point`, `errorbars` and `fit_line` in the units of the data), `energy_bars` (bars of energy or momentum with a dashed total), `errorbars`, `linear_fit` (weighted least squares, gives a `Fit` with slope, intercept, their errors and chi^2), `fit_line`, `read_table` (a CSV file with a header, for the output of a simulation) |
| Orbits and paths | `ellipse`, `kepler` and `true_anomaly` (Kepler's equation by Newton's method), `orbit` (gives an `Orbit` with `point(nu)`, `at_time(frac)`, the foci and the apsides), `semi_axes`, `swept_area` (gives the area), `conic(p, e)` (the points of any orbit, open ones up to `rmax`), `projectile(v0, angle, h0)` (the path with no air down to the ground) |

A short example, a block on a slope with its weight and the normal force:

```python
from phb.figlib import HALF, figure
from phb.figlib import physics as ph


@figure("m1-block-slope", size=(HALF, 1.6))
def block_slope(c):
    s = ph.incline(c, base=3.6, angle=25)
    b = ph.block_on(c, s, 2.2)
    ph.force(c, b.center, (0, -1.4), "m g")
    ph.force(c, b.center, 1.4 * s.n, "N")
```

## Pictures beside the programs

`phb figs` compiles the TikZ figures of a volume in one Tectonic run, cuts the pages apart and converts each to SVG. The PDF and the SVG for the build stay in `.cache/figs/<code>/`, which is not committed. The picture for readers of the repository is `figs/<code>/<name>.svg`, beside the program; a figure of the decorator form gives one SVG for each figure. The SVG is small (numbers rounded to 1/100 pt, no blank space) and the same at each run, so a commit shows only real changes. A `draw(base)` program that makes only a PNG gets `figs/<code>/<name>.png` beside it.

A figure is drawn again only when what it comes from changes. The stamp in `.cache/figs/<code>/<name>.hash` covers the program, its helpers, the preamble of the volume and, for a program that imports `phb.figlib`, the source of the library. The helpers of a program are the files `_*.py` of its folder and each module of the folder that it imports, as `figs/S23/header.py` for `from header import ...`, with the modules those import. A module of the folder that another program imports and that has no figure (no `@figure`, `tikz()` or `draw(base)`) is a helper, not a figure. The source hash covers the files of `data/` and `sims/` that the program and its helpers read too, so a new table of data or a new output of a simulation draws the figure again, and F003 of `phb check` finds a picture drawn from the old files. phb finds those files by the string constants of the program and of its helpers: `os.path.join(ROOT, "data", "E1", "millikan1913", "extract", "table20.csv")` names `data/E1/millikan1913/extract/table20.csv`. When the program makes a name (`metal + ".csv"`) or lists a folder, each file of the deepest folder that it names counts. Only a folder of a volume that a constant names counts, so a label "data" takes no file. A record of phb 0.1.6 and before has the hash with no data files, and F003 finds its picture stale. When the data files did not change after the picture was drawn, `phb figs --rehash --volume <code>` writes the new hash into the record and draws nothing. So a change of a helper or of a data file draws the figures again, and a build draws them again after a change of the style of the library too. The cache does not need to be cleared by hand.

The first run of a new release of phb, or a new clone on a new computer, has no figure in the cache. `phb figs` then does not draw a figure whose picture beside the program is current by its record: the hash of the source, and for a picture of a language the hash of its sidecar, are those of now (F003 finds no fault). It writes the labels of the text into the record when they changed, and prints how many figures it left out. The record has no hash of the preamble and of the source of `phb.figlib`: after a change of the style of the library that must show in the pictures, run `phb figs --force`. A figure of a folder with `figs/<code>/data/` is always drawn when the cache lacks it, because its record does not cover those files. `phb build` and `phb site sync` need the drawing in the cache, so they draw each figure that the cache lacks. `phb site pages` takes the picture beside the program when the cache has none.

Each picture carries a record of where it comes from:

- The SVG has a comment and a `<metadata id="m3-figure">` element just after the `<svg>` tag. The element holds JSON with the keys `name` (the name of the figure), `source` (the program, from the root of the handbook), `function` (the decorated function, or empty for the old forms), `labels` (the labels of the `::: figure` blocks that use the figure), `sha256` (the hash of the program, its helpers and the data files that they read) and, when there is one, `alt`.

```xml
<!-- figure s1-tally-cars from figs/S1/s1-tally-cars.py, function tally_cars; fig:tally-cars -->
<metadata id="m3-figure">{"name": "s1-tally-cars", "source": "figs/S1/s1-tally-cars.py", "function": "tally_cars", "labels": ["fig:tally-cars"], "sha256": "..."}</metadata>
```

- The PDF has the same record in its document information: `Title` is the name, `Subject` is the source and the function (`figs/S1/s1-tally-cars.py:tally_cars`), `Keywords` are the labels, and the key `M3Figure` holds the JSON.
- A PNG has the JSON in a text chunk with the key `m3-figure`.

The check F003 of `phb check` faults when the picture beside a program is missing, or when its `sha256` is not the hash of the program now. It also faults when the `labels` of the record of a picture (in English or in a language) are not the labels of the figure blocks of the text that use the program. A picture drawn before its block had a label has such a record, and `phb figs --volume <code>` writes the labels of the text into it. It draws again only a figure that is not in the store. The fault points at the program and says to run `phb figs --volume <code>` and commit the picture. Pictures drawn before `phb` wrote records have no record; they give one warning for each volume until `phb figs` draws them again.

The record of a picture of a language (`<name>.vi.svg`) also has `sidecar`, the sha256 of the sidecar that translated its labels (`i18n/vi/figs/<code>/<name>.yaml`). With `--lang vi`, F003 faults on such a picture when it is missing, when its `sha256` is not the hash of the program, or when its `sidecar` is not the hash of the sidecar now: an edit of the sidecar needs `phb figs --volume <code> --lang vi` and a commit of the picture. The fault points at the sidecar. A record with no `sidecar` (phb 0.1.6 and before) gives one F003 warning for each volume; `phb figs --volume <code> --lang vi` writes the hash into each record and draws the pictures whose drawing is not in the cache. When the pictures follow their sidecars, `phb figs --rehash --volume <code>` writes the hash into each record and draws nothing.

## The labels in other languages

A figure program keeps its English labels. The labels of a language are in a file beside the translated text, `i18n/<folder>/figs/<code>/<name>.yaml` for `figs/<code>/<name>.py`, which maps each English label to its translation:

```yaml
# The labels of figs/S11/s11-bal-equals-chain.py in Vietnamese.
"(a) one line": "(a) một dòng"
"(b) two lines": "(b) hai dòng"
```

Write the label as `phb check --lang vi` prints it in I006, with its math as it is. A label with no entry or with an empty entry stays English. `phb figs --volume S11 --lang vi` draws each figure that has a file of labels again with the translations, into `.cache/figs/<code>/<name>.vi.pdf` and `.vi.svg`, writes `figs/<code>/<name>.vi.svg` beside the English picture with the same record, and removes the pictures whose file of labels is gone. In Vietnamese the decimal point of a number in a label becomes a decimal comma (`0.5` becomes `0{,}5` in math and `0,5` in text); the coordinates of the drawing do not change. A figure with numbers but no words needs a file of labels too, so that it gets the commas; a file with only a comment line is enough. Commit the picture with the file of labels; I006 warns when it is missing or older than its program. The stamp of a picture covers its file of labels, so a change of a translation draws it again. The Vietnamese PDF, EPUB and web reader use the picture of the language when there is one, and else the English picture. The code is in `phb/figlib/i18n.py`.

## From a figure to its program, and back

`phb figs --where NAME` and `phb figs --where fig:LABEL` print the program of a figure, with its line, and each place in the text that uses it:

```text
$ phb figs --where fig:tally-cars
s1-tally-cars: figs/S1/s1-tally-cars.py:13 (function tally_cars)
  used at content/S1-numbers-to-100/01-how-many/04-see-at-once.md:33 fig:tally-cars
```

`phb figs --index` draws the figures and then writes `figs/<code>/README.md` for each volume: a table with the picture, the program and its line, the labels and the places that use each figure, and at the end the figures that no text uses. GitHub shows this page when a reader opens the folder. Do not edit it; run `phb figs --index` again.

The first line of the docstring of each program (or of each decorated function) names the chapter and the label, so that the program also points to the text.

## Moving figures on the web

A figure of the text can also move on the web: the reader moves a slider, and the picture, a readout of numbers and a sentence change with it. The PDF and the EPUB show the still picture of `fig=`, and so does the web page with JavaScript off. A chapter wants three or more of them. Each one is a folder with two files, so a writer adds one in a few minutes.

1. Make the folder `interactive/<name>/` of the handbook, for example `interactive/gnomons/`. The name is lower case letters, digits and hyphens. phb ships `orbit` and `projectile` (in `site/figures/` of this repository); a handbook may not use these names for its own.
2. Write `figure.yaml`: the inputs (one slider each), the readout, the sentences, and at least one check of the model.

```yaml
inputs:
  - key: n
    label: {en: "Pieces, <var>n</var>", vi: "Số mảnh, <var>n</var>"}
    min: 1
    max: 8
    step: 1
    start: 4                # the value of the still picture
readout:
  - key: sum
    label: "1 + 3 + ⋯ + (2<var>n</var> − 1)"
    unit: ""                # as "m", "s", "°" or "<var>r</var><sub>0</sub>"
    digits: 0
say:
  square:
    en: "The {n} pieces fill a square of {n} by {n} dots."
    vi: "{n} mảnh lấp đầy một hình vuông {n} nhân {n} chấm."
checks:
  - in: {n: 8}
    out: {sum: 64, say: square}
```

3. Write `figure.js`. `model` takes the values of the sliders by key and gives the values of the readout by key (null shows as ∞), and `say`, the key of the sentence. `draw` gives the SVG elements of the picture, in the coordinates of `view`. `t.f2(x)` writes a coordinate with two decimals, `t.num(x, digits)` a number with the decimal mark of the page, and `t.lang` is the language of the page.

```js
phbFigure("gnomons", {
  view: "0 0 200 200",
  model: function (v) { return { n: v.n, sum: v.n * v.n, say: "square" }; },
  draw: function (v, m, t) { return '<circle class="dot-a" cx="100" cy="100" r="' + t.f2(4 * m.n) + '"/>'; },
});
```

4. Name it on the figure of the text: `::: figure fig:gnomons {fig=z0-gnomons width=0.4 interactive=gnomons}`.
   A simulation can also name one: `::: simulation sim:fall (Steps of a fall) {sim=fall interactive=gnomons}`. A simulation has no still picture, so the web page shows the moving figure at the end of the box only when JavaScript runs, and the PDF and the EPUB show the box with its text.
5. Run `phb check`. K006 reports a name of `interactive=` with no folder (a warning until M1 is released: the page shows the still picture, and a simulation shows its text), and a folder with a fault: a missing file, a slider whose start is outside its range, a label with markup other than `<var>`, `<sub>`, `<sup>`, `<i>`, `<b>` and `<em>`, and, when the machine has Node, a check of `figure.yaml` that the model does not pass or a readout key that the model does not give.
6. Run `phb site pages` and open the page. The reader writes the controls under the picture and links `figures/figures.css`, `figures/figures.js` and `figures/<name>.js` in the head of the page, and only on the pages that use them. `site/check_site.py` fails on a moving figure whose page does not load its script.

The classes of `site/figures/figures.css` give the colours of the page in light and dark: `bg`, `axis`, `tick`, `grid`, `ref` (dashed), `path` (the curve, in the accent colour), `alt` (a second curve, dashed), `vel` and `head` (an arrow; a head beside the class of a line, as in `path head`, takes the colour of the line), `dot`, `dot-a` (a dot in the accent colour), `soft`, `muted`, `num` (the numbers of an axis), `lab` (a label), `it` (italic), `sub`, `line` (a solid line in ink), `body` (a block, a cart or a ball: paper with an ink edge), `ground` (a floor or a slope), `force` (a force arrow in the accent colour), the fills `fill-a`, `fill-ink`, `fill-soft` and `fill-grid` (bars and areas), and `a` on a text (in the accent colour). The model and the picture follow the program of `fig=`: the still picture is the state at the start values. The code is in `phb/interactive.py` and `site/figures/figures.js`, and `uv run pytest tests/test_interactive.py` tests them, with the figures of the about page against `site/gen.py`.

### A model that runs a Go simulation

A model that is too large for JavaScript can run the Go simulation of the handbook in WebAssembly. Each volume of the handbook has one bundle, the Go command `sims/web/<code>/` (for example `sims/web/M1/`). It puts an object for each simulation on `phbSim` (for example `phbSim.orbit`) and then calls `phbSimReady("<code>")`; `docs/plan/52-webassembly.md` and `sims/README.md` of the handbook give the functions of each bundle. Write `sim: M1` in `figure.yaml`, and call the functions in `model`:

```js
model: function (v) {
  var p = phbSim.orbit.period(1, 0, v.a);       // null when the arguments are bad
  return { T: p === null ? null : p[0] };
},
```

- `phb site pages` builds the bundle with Go (`go` on PATH, or `PHB_GO`), with `GOOS=js GOARCH=wasm`, and keeps it in `~/.cache/phb/wasm/` (or `$PHB_WASM_DIR`) until a Go file of `sims/` or the version of Go changes. It writes the bundle to `figures/wasm/<code>.<hash>.wasm` and `wasm_exec.js` of the same Go beside it, and only on the sites that use them. A page with such a figure names the two files in the meta tags `phb-wasm-<code>` and `phb-wasm-exec`. With no Go the build gives a warning, and the figures stay still.
- `figures.js` loads the bundle when the figure comes within 300 pixels of the screen, so a page that the reader does not scroll down loads no bundle. Until the bundle runs, and when it does not load, the page shows the still picture. The CSP of the site must allow `'wasm-unsafe-eval'`.
- `phb check` builds the bundle and runs the checks of `figure.yaml` on it in Node. With no Go, K006 does not check these figures.

## Tools

- `uv sync --extra plots` installs matplotlib for `backend="mpl"`. The TikZ figures need only numpy, Tectonic and poppler (`pdfseparate`, `pdftocairo`; the package `poppler-utils` on Debian and Ubuntu, `poppler` in Homebrew). Without one of them `phb figs` stops with the name of the program and its package.
- `uv run python scripts/gallery.py` draws every example of `docs/figures/examples/` into small PNGs in `docs/figures/` and writes [figures/gallery.md](figures/gallery.md).
- `uv run pytest tests/test_figlib.py tests/test_figlib_physics.py` tests the geometry, the depth order, the colour check, the canvas, the kits (the physics kit too), the records and F003.
