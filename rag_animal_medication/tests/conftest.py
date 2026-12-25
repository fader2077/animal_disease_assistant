import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
os.environ["DATABASE_URL"] = "sqlite:///file:test?mode=memory&cache=shared&uri=true"
