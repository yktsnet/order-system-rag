import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_guarantee_list_is_up_to_date():
    done = subprocess.run([sys.executable, REPO / ".claude/scripts/guarantees.py", "list", "--check"], cwd=REPO, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
