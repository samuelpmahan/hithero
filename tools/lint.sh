#!/usr/bin/env bash
# Every linter, one entry point. Each failure message names the fix.
#
#   tools/lint.sh             the whole repo, plus a vulnerability check of requirements.txt
#                             (CI runs this; a failure blocks the deploy)
#   tools/lint.sh FILE...     only these files (quick check while editing)
#   tools/lint.sh --hook      Claude Code post-edit hook (.claude/settings.json): reads the
#                             edit event on stdin, lints that file, and exits 2 on problems
#                             so the agent is shown them and fixes them before moving on.
#
#   tools/lint.sh --install   fetch Biome (below); CI does this on its own
#
# Linters come from requirements-dev.txt (pip install -r requirements-dev.txt), except
# Biome, a single binary fetched from its GitHub release into .tools/ and checked
# against the hashes below before it is used.
set -uo pipefail
cd "$(dirname "$0")/.."

BIOME_VERSION=2.6.10  # bump: new version and hashes (sha256sum of each release binary), and biome.jsonc's $schema
BIOME=".tools/biome-$BIOME_VERSION"
install_biome() {
    local target hash
    case "$(uname -s)-$(uname -m)" in
        Linux-x86_64)          target=linux-x64;     hash=9a81ccc455f1705939cd3220f8b5bc77cd726e2ab81cb7e9e60ecf1b1421bfc6 ;;
        Linux-aarch64)         target=linux-arm64;   hash=3ffda97c1aaaf5bb7a5feb769a5ecd33abacc6bba2fd0ee78eefc97f73fdb823 ;;
        Darwin-arm64)          target=darwin-arm64;  hash=2021b7210f3c6325b815ad53b2dbc6a51cad3938780968b938e992039abe24a4 ;;
        Darwin-x86_64)         target=darwin-x64;    hash=9c30ff311ce77153e89357f8149fcdaf8241290269f727250a08a334e94d4fdc ;;
        MINGW*|MSYS*|CYGWIN*)  target=win32-x64.exe; hash=446814a3b7984c30b6dd97691ce5be77656f1971ca682d3d8c367d0ea09a95ff ;;
        *) echo "lint: no Biome build for $(uname -sm)" >&2; return 1 ;;
    esac
    mkdir -p .tools
    curl -fsSL -o "$BIOME.part" "https://github.com/biomejs/biome/releases/download/%40biomejs%2Fbiome%40$BIOME_VERSION/biome-$target" || return 1
    if [[ "$( (sha256sum || shasum -a 256) < "$BIOME.part" 2>/dev/null | cut -c1-64)" != "$hash" ]]; then
        rm -f "$BIOME.part"; echo "lint: Biome download doesn't match its pinned hash; not using it" >&2; return 1
    fi
    chmod +x "$BIOME.part" && mv "$BIOME.part" "$BIOME"
}
if [[ "${1:-}" == "--install" ]]; then
    [[ -x "$BIOME" ]] || install_biome
    exit $?
fi

hook=0
if [[ "${1:-}" == "--hook" ]]; then
    hook=1
    file=$(python3 -c 'import json, sys; print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))')
    [[ -n "$file" && -f "$file" ]] || exit 0
    set -- "$(realpath --relative-to=. "$file")"
    exec 1>&2  # the agent is shown stderr
fi

need() {  # a missing linter fails CI but never blocks someone's editor
    if [[ "$1" == biome ]]; then
        [[ -x "$BIOME" ]] && return 0
        [[ $whole == 1 ]] && install_biome && return 0
    elif command -v "$1" >/dev/null; then
        return 0
    fi
    echo "lint: $1 not installed (pip install -r requirements-dev.txt; tools/lint.sh --install)" >&2
    [[ $hook == 1 ]] && exit 0
    return 1
}

status=0
run() { "$@" || status=1; }
whole=0; [[ $# -eq 0 ]] && whole=1

if [[ $# -eq 0 ]]; then
    need ruff && run ruff check --quiet .
    need ast-grep && run ast-grep scan . && run ast-grep test --skip-snapshot-tests >/dev/null
    need zizmor && run zizmor --offline --quiet .
    need actionlint && run actionlint
    need biome && run "$BIOME" lint --error-on-warnings
    need djlint && run djlint app/templates --lint --quiet
    # Known vulnerabilities in the pinned packages (asks the PyPI/OSV database, so whole-repo runs only).
    need pip-audit && run pip-audit --requirement requirements.txt --progress-spinner off
else
    for f in "$@"; do
        case "$f" in
            *.py) need ruff && run ruff check --quiet "$f" ;;
        esac
        case "$f" in
            *.py|*.js|*.html) need ast-grep && run ast-grep scan "$f" ;;
        esac
        case "$f" in
            static/js/*.js) need biome && run "$BIOME" lint --error-on-warnings "$f" ;;
            app/templates/*.html) need djlint && run djlint "$f" --lint --quiet ;;
            tools/ast-grep/*|sgconfig.yml) need ast-grep && run ast-grep test --skip-snapshot-tests ;;
            .github/workflows/*) need zizmor && run zizmor --offline --quiet "$f"
                                 need actionlint && run actionlint "$f" ;;
        esac
    done
fi

if [[ $status -ne 0 && $hook == 1 ]]; then
    echo "Lint failed for $1 (output above). Fix it the way the message says rather than silencing the rule." >&2
    exit 2
fi
exit $status
