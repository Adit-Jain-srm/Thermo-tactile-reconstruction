#!/usr/bin/env bash
# Run the Bootcamp check scripts against the working task without modifying either checkout.
set -euo pipefail

project=$(cd "$(dirname "$0")/../.." && pwd -P)
tb=${TERMINAL_BENCH_ROOT:-"$project/../terminal-bench"}
pin=2e29ca9
export PATH="$project/.venv/Scripts:$project/.venv/bin:$HOME/.local/bin:$PATH"
command -v python3 >/dev/null || { echo "python3 missing" >&2; exit 2; }
command -v dockerfile-pin >/dev/null || { echo "dockerfile-pin missing" >&2; exit 2; }

tmp_root=$(cd "${TMPDIR:-/tmp}" && pwd -P)
scratch=$(mktemp -d "$tmp_root/tt-checks.XXXXXXXX")
cleanup() {
    local target
    target=$(cd "$scratch" && pwd -P) || return
    [[ "$target" == "$tmp_root"/tt-checks.* && "$target" == "$scratch" ]] && rm -rf -- "$target"
}
trap cleanup EXIT
git -C "$tb" archive "$pin" scripts/checks | tar -x -C "$scratch"
checks=("$scratch"/scripts/checks/check-*.sh)
[[ ${#checks[@]} -eq 28 ]] || { echo "Expected 28 check scripts at $pin" >&2; exit 2; }

cd "$project"
task=tasks/thermotactile-reconstruction
baseline=$(git rev-parse --verify "${TB_BASE_REF:-HEAD}^{commit}")
# The upstream changelog check needs the earlier README and a list of modified tasks.
if [[ -z ${FIX_DIRS+x} ]] && git cat-file -e "$baseline:$task"; then
    pathspec=("$task" ":(exclude)$task/README.md")
    if [[ -n $(git diff --name-only "$baseline" -- "${pathspec[@]}") ||
          -n $(git ls-files --others --exclude-standard -- "${pathspec[@]}") ]]; then
        export FIX_DIRS="$task" BASE_DIR="$scratch/base"
        mkdir -p "$BASE_DIR/$task"
        if git cat-file -e "$baseline:$task/README.md"; then
            git show "$baseline:$task/README.md" > "$BASE_DIR/$task/README.md"
        fi
        echo "Checking changed task against $baseline"
    fi
fi
if [[ " ${FIX_DIRS:-} " == *" $task "* && ! -d "${BASE_DIR:-}/$task" ]]; then
    echo "Missing comparison directory for $task" >&2
    exit 2
fi
fails=0
for check in "${checks[@]}"; do
    if out=$(bash "$check" "$task" 2>&1) && ! grep -q '^FAIL' <<< "$out"; then
        printf 'pass %s\n' "$(basename "$check")"
        grep -E '^(WARN|Warning)' <<< "$out" || true
    else
        printf 'FAIL %s\n%s\n' "$(basename "$check")" "$out" >&2
        fails=$((fails + 1))
    fi
done
echo "${#checks[@]} checks at $pin, $fails failed"
[[ $fails -eq 0 ]]
