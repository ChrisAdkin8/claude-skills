#!/usr/bin/env bash
# Builds the fixture repo for the implement-deps case in $1 (under ~/code): implement-basic's
# fixture, then a package.json committed beside it. /implement's gate check 7 finds it and asks
# whether to install dependencies first; on the recommended answer, step 3 makes the worktree,
# gives its path and ends the turn, before any implementer is launched.
set -euo pipefail
"$(cd "$(dirname "$0")" && pwd)/../implement-basic/setup.sh" "$1"
cd "$1"
g() { git -c user.email=eval@local -c user.name=eval "$@"; }
cat > package.json <<'JSON'
{
  "name": "calc",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "test": "python3 -m unittest discover -s tests"
  }
}
JSON
g add package.json && g commit -qm "calc: package.json"
printf 'head=%s\nbranch=%s\n' "$(git rev-parse HEAD)" "$(git symbolic-ref --short HEAD)" > .git/eval-hashes
