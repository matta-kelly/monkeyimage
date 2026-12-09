#!/usr/bin/env bash
# The check set of this repo. `just check` and the pipeline both run this file, so green means the same in both places.
#
#   scripts/check.sh          the sets the change touched. On main in the pipeline, every set
#   scripts/check.sh all      every set
#   scripts/check.sh <set>    one set
#   scripts/check.sh --plan   print the sets the change needs, and run none
#
# The three parts below are monkeyimage's. The rest is the template's (kinetic, templates/repo).
set -euo pipefail
cd "$(dirname "$0")/.."

# 1. The sets, cheapest first. The first failure ends the run.
sets="dashes devbox chat units generate"

# 2. Each set's commands.
# generate: the recipe makes a Containerfile.
set_generate() { just generate; }
# devbox: hadolint on devbox/Containerfile, the operator's box image (devbox.yml builds it). Pinned by digest.
hadolint="ghcr.io/hadolint/hadolint:v2.16.1@sha256:e34c5043282e5d76212d5aff8e0cf002fb9348d6ccf19bd487b4a4675a16ff6d"
set_devbox() { podman run --rm -i "$hadolint" hadolint - < devbox/Containerfile; }
# dashes: no em-dash in a note (the house rule).
# chat: the tests of devbox/chat/chat, the chat CLI, with a fake claude and no network.
set_chat() { python3 -m unittest discover -s devbox/chat; }
set_dashes() { ! git grep -n $'\u2014' -- '*.md' || { echo "dashes: an em-dash in the notes above" >&2; return 1; }; }

# units: each unit the recipe's systemd module enables has a file. Ours are the committed files in files/system, so a
# unit left uncommitted fails here, as it does in the build. The rest come from the base image, a package or a stage,
# and are named in from_elsewhere with their source. A new one of those is added there.
from_elsewhere="rpm-ostreed-automatic.timer kanshi.service tailscaled.service keyd.service monke-model.service" # base, base, tailscale, keyd stage, monke stage
set_units() {
  local scope unit missing=0
  while read -r scope unit; do
    case " $from_elsewhere " in *" $unit "*) continue ;; esac
    [ -n "$(git ls-files "files/system/usr/lib/systemd/$scope/$unit")" ] && continue
    echo "units: the recipe enables the $scope unit $unit, but files/system/usr/lib/systemd/$scope/ has no committed file of it" >&2
    missing=1
  done < <(awk '/type: systemd/{on=1} /type: signing/{on=0} on && /^ +system:/{scope="system"} on && /^ +user:/{scope="user"} on && /^ *- [^ ]+\.(service|timer)/{print scope, $2}' recipes/recipe.yml)
  return "$missing"
}

# 3. The sets a changed file needs. A file no rule names needs every set, so a missing rule runs more, never less.
sets_for() {
  case "$1" in
    *.md) echo dashes ;;
    files/* | recipes/*) echo units generate ;;
    devbox/chat/*) echo devbox chat ;;
    devbox/*) echo devbox ;;
    *) echo all ;;
  esac
}

# The files the change touched against the base: each commit since it left it, what is not committed yet, and what is
# not tracked yet. A renamed file counts at both of its paths.
changed() {
  local from
  from=$(git merge-base "${CHECK_BASE:-origin/main}" HEAD) || return 1
  git diff --name-only --no-renames "$from" || return 1
  git ls-files --others --exclude-standard
}

# Every set, when it cannot tell what changed, when nothing did, or on main in the pipeline: the full run that catches
# what a skip missed.
plan() {
  local files file need=""
  if [ "${GITHUB_REF:-}" = refs/heads/main ] || ! files=$(changed 2>/dev/null) || [ -z "$files" ]; then
    echo "$sets"
    return
  fi
  while IFS= read -r file; do
    need="$need $(sets_for "$file")"
  done <<<"$files"
  case " $need " in
    *" all "*)
      echo "$sets"
      return
      ;;
  esac
  local set out=""
  for set in $sets; do
    case " $need " in *" $set "*) out="$out $set" ;; esac
  done
  echo "${out# }"
}

case "${1:-}" in
  "") todo=$(plan) ;;
  all) todo=$sets ;;
  --plan)
    plan
    exit 0
    ;;
  *)
    case " $sets " in
      *" $1 "*) todo=$1 ;;
      *)
        echo "usage: scripts/check.sh [all|--plan|$(echo "$sets" | tr ' ' '|')]" >&2
        exit 2
        ;;
    esac
    ;;
esac

for set in $todo; do
  echo "== $set"
  "set_$set" || {
    echo "check failed at: $set" >&2
    exit 1
  }
done
echo "check passed"
