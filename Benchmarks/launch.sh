#!/bin/bash
# Submit one Mac sweep in the current GUI session. No login item or recurrence.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs .cache Reports
label=local.carameleval."$(id -u)"
domain="gui/$(id -u)"
if launchctl print "$domain/$label" 2>/dev/null | grep -q 'state = running'; then echo 'The local sweep is already active.'; exit 0; fi
if launchctl print "$domain/$label" >/dev/null 2>&1; then launchctl bootout "$domain/$label"; fi
rm -f logs/PAUSE logs/PAUSE-SCORING
.venv/bin/python - "$label" <<'PY'
import plistlib,sys
from pathlib import Path
root=Path.cwd()
with open(root/'.cache/benchmark-once.plist','wb') as f:
    plistlib.dump(dict(Label=sys.argv[1],ProgramArguments=['/bin/bash',str(root/'Benchmarks/worker.sh')],
        WorkingDirectory=str(root),RunAtLoad=True,KeepAlive=False,ProcessType='Background',
        StandardOutPath=str(root/'logs/launch.log'),StandardErrorPath=str(root/'logs/launch.err')),f)
PY
launchctl bootstrap "$domain" "$PWD/.cache/benchmark-once.plist"
echo "Started $label. See Reports/progress.json and logs/sweep.log."
