#!/usr/bin/env bash
# Every linter, one entry point. Each failure message names the fix.
#
#   tools/lint.sh             the whole repo (CI runs this; a failure blocks the deploy)
#   tools/lint.sh FILE...     only these files (quick check while editing)
#   tools/lint.sh --hook      Claude Code post-edit hook (.claude/settings.json): reads the
#                             edit event on stdin, lints that file, and exits 2 on problems
#                             so the agent is shown them and fixes them before moving on.
#
# Linters come from requirements-dev.txt (pip install -r requirements-dev.txt).
set -uo pipefail
cd "$(dirname "$0")/.."

hook=0
if [[ "${1:-}" == "--hook" ]]; then
    hook=1
    file=$(python3 -c 'import json, sys; print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))')
    [[ -n "$file" && -f "$file" ]] || exit 0
    set -- "$(realpath --relative-to=. "$file")"
    exec 1>&2  # the agent is shown stderr
fi

need() {  # a missing linter fails CI but never blocks someone's editor
    command -v "$1" >/dev/null && return 0
    echo "lint: $1 not installed (pip install -r requirements-dev.txt)" >&2
    [[ $hook == 1 ]] && exit 0
    return 1
}

status=0
run() { "$@" || status=1; }

if [[ $# -eq 0 ]]; then
    need ruff && run ruff check --quiet .
    need ast-grep && run ast-grep scan . && run ast-grep test --skip-snapshot-tests >/dev/null
    need zizmor && run zizmor --offline --quiet .
    need actionlint && run actionlint
else
    for f in "$@"; do
        case "$f" in
            *.py) need ruff && run ruff check --quiet "$f" ;;
        esac
        case "$f" in
            *.py|*.js|*.html) need ast-grep && run ast-grep scan "$f" ;;
            tools/ast-grep/*|sgconfig.yml) need ast-grep && run ast-grep test --skip-snapshot-tests ;;
            .github/workflows/*) need zizmor && run zizmor --offline --quiet "$f"
                                 need actionlint && run actionlint "$f" ;;
        esac
    done
fi

if [[ $status -ne 0 && $hook == 1 ]]; then
    echo "Lint failed for $1 (output above). Fix it the way the message says; don't add # noqa without a reason on the line." >&2
    exit 2
fi
exit $status
