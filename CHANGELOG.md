# Changelog

All notable changes to physics3-agent are in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- A generated table of the quantities in the back matter: a block `::: quantities` and `:::`, with no title, no attributes and an empty body, in a file of `99-back/`. The build fills it from `quantities.yaml` with the entries that the volume uses, grouped by chapter, with the columns symbol, name, SI unit and dimension. An entry whose home is a chapter is in that chapter; an entry whose home is the volume or a prerequisite is in the first chapter whose formulas use it, when the symbol has only that entry there. In a translated book the name comes from `i18n/<folder>/quantities.yaml` (the English name, then the name in the language), else from the glossary of the language, else it is the English name in italics. A `::: quantities` block outside `99-back/`, with a title or attributes, or with a body is an S004 fault.
- S012, a fault for a character in math that KaTeX does not take in math mode with the strict settings of the site (`site/tex.mjs`), as the µ of `$1/(1/3.0 + 1/6.0)\ \mathrm{µF}$`. Before, phb check passed it and the site build stopped at the end, after 51 min. The check does not run KaTeX: it uses the list of the characters past ASCII that KaTeX 0.19.1 takes in math mode (° and the Greek letters, for example, but not µ, the micro sign). The body of `\text{...}` (and `\textrm`, `\mbox` and their kin) and the unit of `\qty{value}{unit}` are left alone, as is code. A test makes the list again with node and KaTeX when `PHB_NODE_DIR` is set, and checks that the KaTeX of `site/package-lock.json` is the version of the list.
- `phb release` stores the result of each of its checks by the commit of the handbook, the version of phb (with a hash of its files), the language and the volumes, and a release of a commit with stored results checks nothing again. `phb release vX --stage check` runs and stores only the checks, for `scripts/prebuild.sh` of the handbook. Before, each release checked English and Vietnamese again after the prebuild. (#67)
- `phb release --remote HOST --nice N` sets the nice level of the work on HOST, from -20 to 19 (default 10, the level that was fixed before). (#67)

### Changed

- `phb release` runs the check of English and the check of each active or released language at the same time, each in its own process. Before, they ran one after the other. (#67)
- The packs of the reader are off by default (`PHB_PACK=1` asks for them). Each page is a static file, which runs no Worker code. On 2026-12-20 the packed pages used up the 100,000 Worker requests a day of Workers Free, and each of them gave 429. `site/pack.py`, `phb publish` (the Worker requests of today are read only with `PHB_PACK=1`) and the hourly run follow it: the hourly run packs again on a quiet day only with `PHB_PACK=1`. The pack code stays, for a site near the limit of 20,000 static files. With `PHB_PACK=1`, `pack.py` packs only when `wrangler.jsonc` names a Worker and its `not_found_handling` is `"none"`.
- `site/pack.py`, which `deploy.sh` and `phb publish` run before wrangler, stops a deploy (exit 1) where a page load would run the Worker: a `wrangler.jsonc` with `run_worker_first`, or a `public/` with packed pages and no `PHB_PACK=1` or no Worker. A site with static assets only (no `main`, `not_found_handling` `"404-page"`) passes. A comment of `wrangler.jsonc` does not count.
- The Worker of the site (`site/worker.js`), used only with `PHB_PACK=1`, gives a URL that is not a page of a pack to the static files (`env.ASSETS.fetch`), which give the file, the redirect or the 404 page.

### Fixed

- `handbook_ref` in `/version.json` is the release tag on the handbook commit (the highest one), else the full commit, and not the branch that the fetch took (`main`). `phb publish --release` gives the tag of its release. Before, the site of v0.1.4 said `"handbook_ref": "main"`.
- W003 does not count the attributes of an index mark as a word. In `[force]{.idx}` the attributes are blank, as the word of the span is in the sentence already, so a sentence of 35 words with a mark has 35 words, not 36. Other attributes still count as one word.
- A symbol before a bracket with a power, as `r\left( \frac{T'}{T} \right)^{2/3}`, is r(T'/T) to that power or r times the bracket to that power. Before, the power took r too, a false U003 in M1/12 06-orbital-energy.
- `365.256\ \mathrm{d}`: an upright d after a number, with nothing after it to differentiate, is the day. Before, it was a differential with no dimension, a false U003 in M1/12.
- A sign of geometry in a subscript is a name: `L_\perp` and `F_\parallel` are symbols. Before, phb left out each formula with `\perp` or `\parallel`, so an example with $L_\perp$ gave N001 (M1/09 05-l-not-parallel-to-omega).
- A bold e, as `\mathbf{e}_1` or `\mathbf{e}'_r`, is a unit vector with no dimension, not the charge e. Before, it gave a false U003 in M1/13 04-rotating-frames.
- U008 leaves out a number 1 in the unit of a constant: `1.000\,00\ \mathrm{au}` is one au, which the unit itself defines, not the constant au typed by hand. Before, it gave U008 in M1/12 01-keplers-laws.
- In an example, an input of a mass parameter, as $GM_E = \const{GM_E}$ or $GM = \qty{3.986e14}{m^3/s^2}$, is also an input of the mass, GM over G. So a later $M_E$ in the block has a value. Before, it gave N001 in M1/13 07-limits.
- An entry of `quantities.yaml` whose home is a chapter holds only in that chapter, and in the chapters of its new optional field `chapters`, unless it has the new optional field `global: true`. An entry whose home is a volume holds everywhere, as before. Outside its chapter, an entry of a chapter counts only when no other entry holds and the symbol is not a constant. So m, the magnetic moment of E1/08, is not the m of E1/02 or E1/13, where m is a mass, and c of a chapter does not hide the speed of light in the other chapters. Before, m of E1/08 gave false U003 in E1 chapters 1, 2 and 7.
- A bold symbol and a plain one are not the same symbol for the meanings of the notation. The meaning of `\mathbf{m}` in notation/E.yaml, the magnetic dipole moment, is not a meaning of the plain m, which is a mass. A bold symbol with no meaning of its own takes those of its plain letter, as `\mathbf{B}` of B. Before, every plain m of shelf E was a magnetic moment, which gave false U003 in E1 chapters 1, 2 and 7.
- In an example, a symbol with no input in the block whose entries at the place all name the constant with that symbol is the constant. So e, the entry "elementary charge" of E1, has the value of the constant e. Before, each example of E1 with e and no `\const{e}` gave N001 (20 in E1 chapters 7 to 9).
- In an example, a bold left side is not its plain letter: `\boldsymbol{\ell} = \ell\hat{\mathbf{x}}` gives the vector and is not a formula for the length ℓ, so ℓ stays the input of the block. A bold symbol takes its own value first, else the value of its letter. Before, such a block gave N001 (E1/07 03-mag-force-on-wire).

## [0.1.3] - 2026-12-20

### Added

- A bare power of ten in `\qty`: `\qty{10^4}{N/C}` and `\qty{10^{-3}}{m}` print 10^{4} N/C and 10^{-3} m, with no 1 \times. The value has one significant digit, so an example that prints it agrees with a result from 5\times 10^{3} to 1.5\times 10^{4}. The value of a `\qty` can now hold one level of braces, as `10^{-3}`. (#57)

### Changed

- The figure store (`$PHB_FIG_DIR`, else `$XDG_CACHE_HOME/phb/figs`) keeps the alt text of each figure, `alt.txt` beside the drawing. A figure from the store then runs no program: in a new clone of the handbook at a103b59 on server3, `phb figs` of M1 and E1 with a full store ran the programs for their alt text only, 315 s of 418 s. Now `phb figs` of a new clone with a full store takes 118 s for en and vi together, and a cold `scripts/prebuild.sh` (a new clone, a full figure store) takes 262 s for en and 389 s for vi. An entry of an older phb runs its program once and gets its `alt.txt`. A store entry with an empty alt text runs no program either. (#56)

### Fixed

- A unit takes the prefix macros of siunitx, as `\micro` in `\qty{20}{\micro T}`, and `\kilo`, `\milli`, `\mega`, `\nano`, `\pico` and the others from `\quecto` to `\quetta` (#58). Before, phb could not read the unit, `expand` left the `\qty` as it was, and tectonic stopped on E1 chapter 8 with "Undefined control sequence".
- U005 (a `\qty` that phb cannot write) and U007 (a `\const` that phb cannot write) are faults now, not warnings (#58). Such a macro stays in the text as it is and stops the PDF. The check of a `\qty` uses the code of `expand`, so the check and the book agree.
- U008 matches a constant by its number and its unit. A number with a unit, in `\qty{1.0e5}{N/C}`, before `\ \mathrm{N/C}` or before `N/C` in the prose, is the value of a constant only when the constant has the dimension of that unit, and phb compares the number in SI units (`\qty{101.325}{kPa}` is atm). Before, \qty{1.0e5}{N/C} was the standard atmosphere. A number with no unit can be any constant, as before. (#51)
- In an example or an estimate, the symbol g with no input in the block is the constant g of `constants.yaml` (9.81 m/s^2), as if the block gave $g = \const{g}$. An input of g in the block comes first. (#54)
- U'(x) and U''(x), with no entry of their own in `quantities.yaml`, are the derivatives of U by x: the dimension of U over that of x, or of x^2. Before, U'(x) had the dimension of U, a false U003 in M1/06 05-energy-diagrams. (#54)
- dV and d\tau can be an element of volume, and dA and dS an element of area, whatever the letter stands for. So $\mathrm{d}q = \rho\,\mathrm{d}V$ passes in E1, where V is the electric potential. (#54)
- The limits of an evaluation bracket are not an exponent: in `\left[\frac{x^3}{3}\right]_{-L/2}^{L/2}` and `\left[-\frac{1}{r}\right]_0^R` the bracket has the dimension of its content, and L/2 and R gave a false U004. A bracket with an exponent and no lower limit, `[v t]^2`, is still a power. (#53)

## [0.1.2] - 2026-12-20

### Added

- A simulation with `interactive=<name>` shows the moving figure at the end of its box on the web page (`filters/site.lua`). The figure has no still picture and no caption: the reader puts the controls at its end, and `figures.js` draws it with the title of the box as its label. With JavaScript off the box shows its text only. The simulation of Z0, sim:fall, shows `gnomons`. (#44)
- `site/figures/figures.css` has the classes `line`, `body`, `ground`, `force`, `fill-a`, `fill-ink`, `fill-soft`, `fill-grid` and `a` (a text in the accent colour) for the moving figures of M1, in the colours of the page in light and dark. (#44)
- Moving figures on the web (`phb/interactive.py`, `site/figures/`). A moving figure is a folder with `figure.yaml` (the sliders, the readout, the sentences and the checks of the model) and `figure.js` (`phbFigure(name, {view, model, draw})`). phb ships `orbit` and `projectile`, the figures of the about page; a handbook adds its own in `interactive/<name>/`. A figure of the text names one with `interactive=<name>`. The reader writes the controls under the still picture and links `figures/figures.css`, `figures/figures.js` and `figures/<name>.js` only on the pages that use them; `site/figures/figures.js` starts the figure, and with JavaScript off the page shows the still picture. The Vietnamese page has the Vietnamese labels and the decimal comma. (#41)
- K006 also knows the moving figures of the handbook in `interactive/`, and each folder of `interactive/` must hold a `figure.yaml` and a `figure.js` that pass their checks, with the checks of the model in Node when the machine has it. (#41)
- `site/check_site.py` fails on a moving figure whose page does not load `figures/figures.js` and `figures/<name>.js`. `site/build.sh` copies the figures of phb to `/figures/` for the pages of the shell. A packed page with a moving figure loads as a whole page (`site/pack.py`), so that its scripts run. (#41)
- The optional field `status` of `volume.yaml`, `draft` or `complete` (another value is S003). A volume with `status: draft` is a draft, so an open reference is R010, a warning, even when each chapter of `volume.yaml` has a folder. With no `status`, a volume is a draft while `volume.yaml` lists a chapter with no folder, as before. The handbook sets `status: draft` for M1 and E1 and removes it at the minor release of the volume. (#46)
- `site/gen.py`: the readouts of the about page carry the keys, the decimals and the sentences of the moving figures (`data-key`, `data-digits`, `data-say-*`). (#41)
- The test volume Z0 has a moving figure, `gnomons` (fig:gnomons). `tests/test_interactive.py` tests the registry, the checks, the page of the reader, and the figures of the about page against `site/gen.py`. `docs/figures.md` tells a writer how to add a moving figure. (#41)
- `phb check --summary` prints a Markdown table of the U and N diagnostics, with one row for each chapter and one column for each code, in place of the list. It shows where the warnings are before phb v0.2.0 makes them faults. (#49)
- A symbol with a mark (`\dot{m}`, `\ddot{x}`, `\bar{v}`, `\overline{v}`, `\hat{x}`, `\tilde{x}`, `v'`, `v^\prime`) is a key of its own in the notation and in `quantities.yaml`: `\dot m` can be a mass rate in kg/s. A symbol with a mark and no entry of its own has the dimension of its letter, and a dot is a time derivative, as before. In an example, $\dot{m} = \qty{2}{kg/s}$ is an input of its own, and $\bar{v}$ is not the value of v. (#49)
- A vector in components: `\qty{(3, -2)}{m}`, `(3, 4)\ \mathrm{m/s}` and `(\qty{3}{m}, \qty{-2}{m})` have the dimension of their unit. `\qty` writes the components with the decimal mark of the language (`(3{,}5; 4)` in Vietnamese). An example can give a vector as an input; a result that uses a vector has no one value, so N001 and N002 leave it. (#49)
- `phb build --draft`: a quick PDF of each volume, `build/<code>-draft.pdf`, with the preamble of the volume and no cover, title page, copyright page, contents or EPUB, for a look while you write. With `--chapter 3` (and one volume) it builds chapter 3 alone, `build/M1-draft-3.pdf`. Tectonic starts from the aux files of the last draft, and a draft goes into no store and no budget record. `phb build --all` is `--volume all`, so `phb build --all --draft` of `scripts/ci.sh` of the handbook runs. (#50)

### Changed

- `phb build --no-cache` and `phb build --formats tex,pdf` also start tectonic from the aux, toc and bookmark files of the last build of the volume (`<store>/aux/<code>`), and keep theirs there. Tectonic still runs until the files are stable, so the PDF is the same, and a build after a small change takes one or two passes in place of three. (#48)
- `phb build` builds the EPUB of a volume at the same time as its PDF: pandoc of the EPUB runs in a thread beside tectonic. Before, the EPUB started when the PDF was done. Pandoc writes `epub.part` and phb renames it to `main.epub` when it is complete, so the cleanup of tectonic, which removes the files `main.*`, cannot remove it. (#42)
- The sliders of a moving figure are in a grid, one row for each slider: its label, then the slider (`site/figures/figures.css`). Before, with three sliders a label could sit alone at the end of a line. (#47)
- K006 for an `interactive=` name that is not in the registry is a warning until M1 is released (`PLANNED_MOVING_IS_FAULT` in `phb/md.py`). The text of M1 and E1 names its planned moving figures before they exist, so phb check of the handbook stays at 0 faults. The page shows the still picture of such a figure, and the box of such a simulation with its text. A folder of `interactive/` with a fault is still a fault. (#44)
- `phb build` runs pandoc on each chapter of a volume at the same time (`$PHB_PANDOC_JOBS`, else `$PHB_JOBS`, else the cores) and keeps the LaTeX of each chapter in the pandoc store (`$PHB_PANDOC_DIR/latex`). The joined LaTeX has the same bytes as before. A build after a change of one chapter runs pandoc on that chapter only. (#45)

### Fixed

- In an example, `\const[4]{R_E}` is the value of the constant. Before, the digits in brackets hid the constant, and its result was N001. (#49)
- A lone d over a part with no d is a symbol and not a derivative: `\frac{d}{2}` and `\frac{d^2}{4z^2}` (a distance) gave a false U003. (#49)
- The test handbook: the Vietnamese file of sim:fall records the hash of its English file again, and the Z0 test of the forms accepts a simulation with a moving figure. Since #44, four tests failed. (#52)

## [0.1.1] - 2026-12-19

### Added

- The test volume Z0 has each physics block kind: a law with its evidence, a model, a derivation, an estimate, an experiment with its source, a home lab with a safety block, an activity with an adult, a simulation with its Go program and test in `sims/Z0/fall/`, and two misconceptions, in English and Vietnamese. A test runs `go test` on the programs of `sims/`.
- The checks of the problems (`::: exercise`): the level is 1, 2 or 3, the kind is one of `estimation`, `derivation`, `computation`, `data` and `context` (S004), `lean=` and `compute=` are true or false, and `sim=` names a simulation in `sims/<code>/<name>/` (E006). Each problem has an answer in `solutions.md`, a problem of level 1 or 2 has a solution and a problem of level 3 has a hint (E005, a fault). A problem with no answer is a warning until the commit of phb v0.2.0, which sets `ANSWER_IS_FAULT` in `phb/md.py`. The answer of a problem goes to the appendix of solutions with its hint and its solution, and the problem links to it.
- F006: each figure has alt text, from `alt=` on the block or else from the alt of its program. In a translation the sidecar of the program translates the alt of the program. The EPUB and the web page use the alt text. F006 is a warning in v0.2.0 and becomes a fault when M1 is released (v0.5.0).
- The units check (#5). `phb check` reads `quantities.yaml` and `constants.yaml` of the handbook. It finds the dimension of each symbol of each labelled display, and of each display and each inline relation in a law, a model, a definition, a derivation, an example and an estimate. Both sides of a relation and the terms of a sum must have one dimension (U003), and the argument of exp, log, sin and the other functions, and each exponent, must be a pure number (U004). A symbol that is in neither file is U002, a bad `\qty{value}{unit}` is U005, and a bad entry of `quantities.yaml` is U001. The dimensions, the units and the reader of the formulas are in `phb/dims.py`, the check in `phb/quantities.py`. A handbook without `quantities.yaml`, and a volume with `units: natural`, have no units check. A number with its unit in roman, as `1.89\ \mathrm{s}` or `5.0\ \text{m/s}^2`, has the dimension of the unit, and `\mathrm{N}` alone is the newton.
- `\const{key}` and `\qty{value}{unit}` (#6). `phb` writes each of them as LaTeX, in the mathematics and in the prose, with the decimal mark of the language (a comma in Vietnamese). A constant of `constants.yaml` has 2 significant digits at the elementary level, 3 at the middle level, 4 at the high level, and all its digits with its uncertainty from the undergraduate level on; `\const[4]{G}` and `\const[full]{G}` choose the digits. `phb check` gives U006 for a bad entry of `constants.yaml`, U007 for a `\const` that names no constant, U008 for a number typed by hand that is the value of a constant at its printed digits, and U005 for a `\qty` that does not parse. The test handbook has `constants.yaml`, and Z0 uses each constant through `\const{}`.
- The check of the computed examples and the estimates (#7, `phb/examples.py`). In an `example` or an `estimate` block, an input is a relation as $h = \qty{20}{m}$, $\Delta t = \qty{2.5}{s}$ or $g = \const{g_n}$, and a result is a relation with a formula and a printed value, as $v = \sqrt{2 g h} = \qty{19.8}{m/s}$. phb computes each result from the inputs of the block, the results before it and the constants of `constants.yaml`. A result before an input of the block uses that input. In an example, a value after `=`, `\approx` or `\simeq` is the computed one at the printed precision (N002), and a value after `\sim` is within a factor of 3; in an estimate, each value is within a factor of 3 (N003). A result that phb cannot compute is N001, but a relation with the value 0 (a condition) and a relation with no `\qty` whose left side is not one symbol (an equation for an unknown) are left. The units check reads a number with groups of digits, as `384\,400` and `1.523\,69`, as one number.
- H001 to H003, the safety check of the labs (`phb/safety.py`): a safety block in each home lab, `adult=true` in an elementary or a middle volume for heat, a sharp tool, small parts, or water and electricity, and nothing of the never list of section 41.6 of the plan. The words are in English and Vietnamese (`phb/i18n/*/safety.yaml`), and `phb check --lang vi` checks a Vietnamese lab with the Vietnamese words.
- `phb roadmap check`: the checks of the roadmap of the plan (`docs/plan/roadmap/` of the handbook), with the output of the prototype `tools/catalogue.py check`, `tools/catalogue.py coverage` and `tools/regen.py --check`. `phb roadmap regen` writes the generated tables, and `phb roadmap print CMD` prints one of them. phb reads the catalogue as data and runs no code of the handbook. `PHB_ROADMAP` names the `roadmap.yaml` of Math 3.0 for the check of the `math3:` codes (the prototype reads `MATH3_ROADMAP`).
- `phb.figlib.physics`, the physics kit for figures: forces (with a colour for each kind of force), components and sums of vectors, free-body diagrams, blocks, balls, carts, stick people, the sign of a centre of mass, surfaces, springs, pulleys, ropes over pulleys, inclines, the field lines and the equipotentials of point charges, circuit parts (resistor, capacitor, inductor, battery, switch, meter, lamp, current), plot frames with units, frames for a plot in a box of a drawing (`Frame`), energy bars, error bars, a weighted straight-line fit, CSV tables, orbits by Kepler's equation, conics of any eccentricity and the paths of projectiles. The helpers cover what the chapters of M1 drew with their own code. Import it with `from phb.figlib import physics as ph`. Ten new examples are in the gallery, and `tests/test_figlib_physics.py` tests the kit.
- In Vietnamese figures (`phb figs --lang vi`) a decimal point in a label becomes a decimal comma: `0.5` becomes `0{,}5` in math and `0,5` in text. The coordinates of the drawing do not change.
- The units check reads the notation of the shelf first (`notation/M.yaml` for the volumes of shelf M) and `quantities.yaml` second. Of the entries of a symbol in `quantities.yaml`, it takes those whose name has the meaning that the notation gives at the place: a meaning local to the chapter first, then an entry whose home is the chapter, then a meaning of the whole shelf. A letter of the notation with an index, as a_0 in shelf M where a is the acceleration, is a value of the quantity of the letter and not a constant (the Bohr radius), unless the meaning of the letter names the constant. The entries of another shelf count only when the shelf has none, so that a clash is one inside a shelf.
- An entry of `constants.yaml` can have `digits`, the significant digits that `\const{key}` prints at every level, and a `note`. The constant `g` of the handbook, 9.81 m/s^2 with `digits: 3`, prints 9.81 at every level. U008 lets 9.81 pass right after the symbol g (`g = 9.81`, `g = \qty{9.81}{m/s^2}`), and names the constant whose value is nearest to the typed number, so 9.81 names g and not g_n.
- `phb release --remote HOST` runs the check and the builds of a release on a server and uploads the files from your computer, so the server needs no GitHub login. phb copies itself to `~/physics3/release/agent` on the server, clones the handbook at the commit of the tag (or of `--ref`, main by default), cleans the clone and runs `phb release --stage build` there; `~/physics3/release/env.sh` sets the PATH and the caches. `--out` names the folder for the files. `$PHB_RELEASE_REMOTE` gives the default host.
- The notes of a release start with the section of its version in `CHANGELOG.md` of the handbook (`## [0.1.3] - 2026-12-18` or `## v0.1.3`), and list the written chapters of each volume and the open issues with the label `doubt`. A real release with no such section stops; a dry run warns.

### Changed

- `phb figs` and `phb build` draw `$PHB_FIG_JOBS` figures at once (processes for the volumes, and pdftocairo runs in a volume), else `$PHB_JOBS`, else as many as the cores. Before, the count was always the cores, so 20 agents on one server of 8 cores ran 160 drawings at once.
- A comment line, as `<!-- phb:allow U003 reason -->`, prints nothing, so a paragraph with an allowance before its display stays one paragraph. Before, the comment printed as an empty line and split the paragraph.
- N001 and N002 leave a condition or an equation for an unknown, as $s^3 - 3s = 0$, also when phb can compute its left side: its symbols are the unknowns, not the values that the block gave them before (a false N002 in M1/06-work-and-energy/05-energy-diagrams).
- U001 to U008 and N001 to N003 are warnings while the writers convert the text to `\qty{}{}` and `\const{}`, so that the main branch of the handbook stays clean. The commit of phb v0.2.0 sets `UNITS_ARE_FAULTS` in `phb/constants.py`, and they are faults again.
- The printed name of an exercise is "Problem" (in Vietnamese "Bài tập"), and the level of a problem is 1 to 3, not 1 to 4.
- The problems of Z0 have their kinds and answers, and its figures have alt text.
- I001 does not compare `alt=` on a block: the alt text of a figure is reader text, as the title is, and a translation may change it or leave it out.
- The PDF and the EPUB of every volume have the rust red A1381B of the site as their accent (headings, rules, the boxes of the statements and the links), in place of the hue of the shelf (`util.book_accent()`). The shelf still gives the cloth of the cover.
- S002, a chapter with no notes, summary or problems yet, does not stop a patch release (`vX.Y.Z` with Z above 0), which ships the draft of a volume in progress. The notes list the chapter. A minor release still needs each chapter whole.
- The web reader gives a page and a card to a volume with a plan of chapters in `volume.yaml` before its first chapter: its cover, what it teaches and its state. It has no Start button and no contents, and its front matter waits for the first chapter.

### Fixed

- The EPUB passes epubcheck on MathML: a stretchy token that is not an operator, as the slash of `\big/`, is an `<mo>`, not an `<mi>` with `minsize` and `stretchy` (RSC-005), and `content.opf` declares the MathML of `nav.xhtml` when a heading of the contents has mathematics (OPF-014).
- A picture in a page of the reader has no `style` attribute and no `<style>` element, which the Content-Security-Policy of the site blocks and `check_site.py` refuses: each declaration of a matplotlib picture becomes a presentation attribute, and a `<style>` with only a rule for `*` goes to the `<svg>` element.
- `phb figs` finds a figure whose `@figure(...)` goes on to more lines, as with a long `alt` text. Before, such a program failed with "no @figure".

## [0.1.0] - 2026-12-18

### Added

- The physics blocks of the content format: `law`, `model`, `derivation`, `estimate`, `experiment`, `lab`, `safety`, `simulation`, `misconception` and `state` (phb/blocks.py). Laws, models, derivations, estimates, experiments, labs and simulations take a number from the counter of the statements; a law, a model and a derivation take a Lean tie as a statement does. Each block has its LaTeX environment, its EPUB style and its words in English and Vietnamese. S004 checks the attributes of a lab (`kind`, `kit`, `data`, `adult`), the program of a simulation (`sim`) and that a safety block is inside a lab.
- K001 to K006: the evidence of a law, the source of an experiment, the program, the test and the README of a simulation in `sims/<code>/<name>/`, the section or the lab of a misconception, the volume, the date and the sources of a state, and the moving figure that `interactive=<name>` on a figure or a simulation names in the registry `site/figures/`.

### Changed

- L006: while `lean/book.json` does not exist, a `::: lean` box with no tie is a warning, not a fault, so that the writers can put the boxes in before physics3-lean exports the file. It is a fault again once the file exists.
- The accent of the figures is the rust red A1381B of the site in every volume (`accent`, also named `rust`), in place of the teal hue of the shelf. `style.ACCENT_DARK` F2A07F is the accent of the site in dark mode, for a dark variant of a figure; phb draws none yet. The shelf hue of a volume is in `style.shelf_accent()`, and the PDF headings still use it. The cache of a figure does not follow the library: draw the figures again with `phb figs --volume <code> --force`.
- A label is at least 9 pt (`style.LABEL_MIN`), and a number on a tick at least 8 pt (`style.TICK_MIN`, `label(..., tick=True)`): a program that asks for a smaller size gets these. The words of a grey label are in `mutedtext` 4B5563, a darker grey than the grey lines. A `\frac` in a label is set at the size of the label, as `\dfrac` (not on a tick).

## [0.0.2] - 2026-12-17

### Added

- The 12 shelves of Physics 3.0 in the site tools: S School physics, F Foundations and methods, M Mechanics and dynamics, E Electromagnetism, optics and plasma, T Thermal and statistical physics, Q Quantum physics and quantum information, R Relativity and gravitation, C Condensed matter and materials, H Nuclear, particle and field theory, A Astrophysics and cosmology, B Physics of life, Earth and technology, X Frontiers.
- A cloth colour and a cover picture for each shelf (`phb/cover.py`): error bars on a power law (F), the phase portrait of a pendulum (M), the field of a dipole (E), the Maxwell distributions (T), the levels of the harmonic oscillator (Q), a spacetime diagram (R), a crystal lattice (C), tracks in a bubble chamber (H), orbits round a star (A), a double helix (B) and a Lissajous figure (X). The school shelf has a pendulum, with its own picture for S1, S2, S4 and S5.
- The names of the shelves in English and Vietnamese (`shelf.*` in `strings.yaml`).
- The figures of the about page (`site/gen.py`): Figure 1, the orbit of a planet for a launch speed, and Figure 2, the path of a ball for a launch angle, each with its readout. Table 1 of the map page: the 181 volumes of the roadmap by shelf and level. Each part is also in Vietnamese. The markers are `gen:orbit`, `gen:orbit-readout`, `gen:projectile`, `gen:projectile-readout` and `gen:shelf-map`, each also with `-vi`.
- The words of the home page for physics (`site/home.py`), in English and Vietnamese.
- `tests/test_site_physics.py`: the names of the shelves, the map, a card of each shelf on the home page in English and Vietnamese, the colours, the Worker `physics3` and the domain, and the env file of the deploy (`PHYSICS3_ENV`, else `$HOME/data/.env`) with no secret in the output.

### Changed

- The examples of the README use the volumes of Physics 3.0.
- `site/gen.py` does not have the old figures of the copy (a linear map and the Riemann sums) and their markers `gen:linear-map` and `gen:riemann`.

## [0.0.1] - 2026-12-17

### Added

- `phb` 0.0.1 is a copy of `mhb` 0.2.32 of tamnd/math3-agent at commit 1c97b0d. The history of the code before this copy is in the CHANGELOG of tamnd/math3-agent.
- The package, the command and the entry point are `phb`. The variables `MHB_*` are `PHB_*`, `MATH3_ENV` is `PHYSICS3_ENV` and `MATH3_SITE` is `PHYSICS3_SITE`.
- The names in the code, the docs, the strings and the tests are those of Physics 3.0: the domain physics3.tamnd.com, the Worker `physics3`, and the repositories tamnd/physics3-handbook, tamnd/physics3-lean and tamnd/physics3.
- The LaTeX style is `tex/physics3.sty` and the pandoc filter is `filters/phb.lua`. The LaTeX macros start with `\phb`.
- The rule codes are the same as in `mhb`, so that a fault has the same code in the two projects.
- The test volume Z0 keeps its mathematics, because it tests the format.
- CI: `.github/workflows/ci.yml` runs `scripts/ci.sh` on each push to `main` and on each pull request, with pinned actions, pandoc 3.14 and Tectonic 0.17.0, read-only permissions and one run for each ref.
- Releases: `.github/workflows/release.yml` runs on the push of a tag `v*`. It checks that the tag is the version of `phb`, runs `uv build` and attaches the wheel and the sdist to the release. Only this job can write to the repository, and its actions are pinned by SHA.
- Dependabot updates the GitHub Actions and the uv lock each week, with the label `kind/ci`.
