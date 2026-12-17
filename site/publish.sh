#!/usr/bin/env bash
# Publish Physics 3.0 in one run: check, build the books, release (with --release), build and deploy the site, verify.
# This runs `phb publish` from the checkout of physics3-agent that holds this script, with its locked environment, so
# that cron or a coordinator can call it from any folder. All options go to phb publish (see phb/publish.py).
#
#   bash site/publish.sh --dry-run
#   bash site/publish.sh                      # deploy the site of handbook main
#   bash site/publish.sh --release patch      # and a release of the handbook with the next patch number
#
# A publish takes 20 minutes or more, and the checkout can move to another release in that time (a shared checkout
# that other agents update). phb reads its data files (strings.yaml, the filters, site/*) while it runs, so a move
# mixes two versions: the Python of one and the files of the other. So the script first copies the committed files
# of the checkout to a folder of its own (PHB_PUBLISH_SNAPSHOT=0 runs the checkout as it is) and removes the copy at
# the end.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
if [[ ! -f "$repo/pyproject.toml" ]]; then
  echo "publish: $repo is not a checkout of physics3-agent; run phb publish instead" >&2
  exit 4
fi
if [[ "${PHB_PUBLISH_SNAPSHOT:-1}" == 0 ]] || ! git -C "$repo" rev-parse --verify -q HEAD >/dev/null 2>&1; then
  exec uv run --quiet --locked --project "$repo" phb publish "$@"
fi
tmp="${TMPDIR:-/tmp}"
snap="$(mktemp -d "${tmp%/}/phb-publish.XXXXXX")"
trap 'rm -rf "$snap"' EXIT
git -C "$repo" archive --format=tar HEAD | tar -x -C "$snap"
echo "publish: physics3-agent $(git -C "$repo" describe --tags --always HEAD) copied to $snap" >&2
rc=0
uv run --quiet --locked --project "$snap" phb publish "$@" || rc=$?
exit "$rc"
