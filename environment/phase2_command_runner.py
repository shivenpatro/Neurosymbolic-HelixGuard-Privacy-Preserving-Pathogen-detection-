"""Record exact Phase 2 subprocess commands and outcomes; no shell expansion."""
import argparse
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument("--label", required=True)
parser.add_argument("--timeout", type=int, default=1800)
parser.add_argument("command", nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ["--"] else args.command
if not command:
    parser.error("command required")
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
tick = time.perf_counter()
try:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=args.timeout)
    entry = dict(label=args.label, command=command, display_command=subprocess.list2cmdline(command),
                 started_at_utc=started, elapsed_seconds=time.perf_counter()-tick,
                 exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
except Exception as error:
    entry = dict(label=args.label, command=command, display_command=subprocess.list2cmdline(command),
                 started_at_utc=started, elapsed_seconds=time.perf_counter()-tick,
                 exit_code=None, error=repr(error))
with (ROOT / "environment/phase2_resume_commands.jsonl").open("a", encoding="utf-8") as stream:
    stream.write(json.dumps(entry, ensure_ascii=True)+"\n")
print(json.dumps(entry, indent=2, ensure_ascii=True), flush=True)
sys.exit(entry["exit_code"] if isinstance(entry["exit_code"], int) else 1)
