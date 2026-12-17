# Changelog

All notable changes to physics3-agent are in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
