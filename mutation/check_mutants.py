import ast
import sys
from pathlib import Path

root = Path(".")
py_files = [p for p in root.rglob("*.py") if "mutation" not in p.parts]

for p in py_files:
    try:
        src = p.read_text(encoding="utf-8")
        ast.parse(src, filename=str(p))
    except SyntaxError as exc:
        print(f"Syntax error in {p}: {exc}")
        sys.exit(1)

print(f"Verified {len(py_files)} Python files cleanly.")
sys.exit(0)
