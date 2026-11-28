#!/bin/bash
# Run the 28 official check-*.sh scripts (pinned commit 2e29ca9) against a mirrored copy of the task.
# Usage (Git Bash): bash authoring_notes/tools/run_static_checks.sh
set -uo pipefail

PROJECT="/c/Users/aditj/New Projects/Thermo-tactile-reconstruction"
TB="/c/Users/aditj/New Projects/terminal-bench"
TASK=thermotactile-reconstruction

export PATH="$PROJECT/.venv/Scripts:$HOME/.local/bin:$PATH"
command -v python3 >/dev/null || { echo "python3 missing"; exit 2; }
command -v dockerfile-pin >/dev/null || { echo "dockerfile-pin missing"; exit 2; }

rm -rf "$TB/tasks/$TASK"
cp -r "$PROJECT/tasks/$TASK" "$TB/tasks/$TASK"

cd "$TB" || exit 2
echo "check scripts: $(ls scripts/checks/check-*.sh | wc -l) at $(git rev-parse --short HEAD) (scripts pinned to 2e29ca9)"
fails=0
for check in scripts/checks/check-*.sh; do
    out=$(bash "$check" "tasks/$TASK" 2>&1)
    rc=$?
    if [ $rc -ne 0 ] || echo "$out" | grep -q '^FAIL'; then
        status=FAIL
        fails=$((fails + 1))
    else
        status=pass
    fi
    printf '%-4s %s\n' "$status" "$(basename "$check")"
    echo "$out" | grep -E '^(FAIL|WARN|Warning|INFO)' | sed 's/^/       /'
done
echo "TOTAL FAIL: $fails"
