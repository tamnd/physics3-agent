#!/usr/bin/env bash
# Build the site of Physics 3.0 and deploy it as a Cloudflare Worker with static assets at https://physics3.tamnd.com.
# The settings are in wrangler.jsonc of the site checkout (tamnd/physics3).
#
# Needs CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID. When they are not in the environment, the script reads them
# from $HOME/data/.env (or the file in PHYSICS3_ENV). The values are never printed.
#
#   phb site deploy [--no-build] [--dry-run] [--site DIR]
#   bash deploy.sh [--no-build] [--dry-run] [DIR]     the same without phb (DIR defaults to $PHYSICS3_SITE, else .)
#
# Without --no-build it first runs build.sh --check; with --no-build it deploys the public/ folder as it is. With
# --dry-run, wrangler reads the settings and the assets and uploads nothing, and the secrets are not needed.
#
# Before wrangler, pack.py stops the deploy when wrangler.jsonc has run_worker_first or public/ has packed pages
# with no PHB_PACK=1: a page load would then run the Worker, which Workers Free allows 100,000 times a day. Each page
# is a static file. With PHB_PACK=1, pack.py puts the pages of each chapter into one file (pack.txt) that a Worker
# reads. A folder that is packed stays as it is.
set -euo pipefail

tools="$(cd "$(dirname "$0")" && pwd)"
build=1
dry=""
root=""
for a in "$@"; do
  case "$a" in
    --no-build) build="" ;;
    --dry-run) dry=1 ;;
    -*) echo "deploy: unknown option $a" >&2; exit 2 ;;
    *) root="$a" ;;
  esac
done
root="$(cd "${root:-${PHYSICS3_SITE:-.}}" && pwd)"
if [[ ! -f "$root/wrangler.jsonc" ]]; then
  echo "deploy: $root has no wrangler.jsonc; give the checkout of tamnd/physics3" >&2
  exit 1
fi
if [[ -z "$dry" ]] && [[ -z "${CLOUDFLARE_API_TOKEN:-}" || -z "${CLOUDFLARE_ACCOUNT_ID:-}" ]]; then
  env_file="${PHYSICS3_ENV:-$HOME/data/.env}"
  if [[ ! -f "$env_file" ]]; then
    echo "deploy: CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID are not set and $env_file does not exist" >&2
    exit 1
  fi
  set -a
  # shellcheck disable=SC1090
  source "$env_file"
  set +a
fi
if [[ -z "$dry" ]]; then
  : "${CLOUDFLARE_API_TOKEN:?not set}" "${CLOUDFLARE_ACCOUNT_ID:?not set}"
  export CLOUDFLARE_API_TOKEN CLOUDFLARE_ACCOUNT_ID
fi

if [[ -n "$build" ]]; then
  bash "$tools/build.sh" --check "$root"
fi

"${PYTHON:-python3}" "$tools/pack.py" "$root/public"

cd "$root"
if [[ -n "$dry" ]]; then
  npx -y wrangler@4 deploy --dry-run
else
  npx -y wrangler@4 deploy
fi
