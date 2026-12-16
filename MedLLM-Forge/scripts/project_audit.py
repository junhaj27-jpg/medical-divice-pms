"""Read-only AST/text inventory; findings are leads, not fabricated runtime proof."""
import ast
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", "node_modules", "artifacts", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}


def audit():
    files = []
    for directory, children, names in os.walk(ROOT):
        children[:] = [name for name in children if name not in EXCLUDED]
        files.extend(Path(directory) / name for name in names if Path(name).suffix in {".py", ".tsx", ".ts"})
    symbols, findings, parse_errors, tables = [], [], [], []
    for path in files:
        relative = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8-sig")
        if path.suffix == ".py":
            try:
                tree = ast.parse(text)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        symbols.append({"file": relative, "name": node.name, "line": node.lineno, "kind": type(node).__name__})
                    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__tablename__" for t in node.targets):
                        if isinstance(node.value, ast.Constant):
                            tables.append({"name": node.value.value, "file": relative})
            except SyntaxError as exc:
                parse_errors.append({"file": relative, "line": exc.lineno, "error": exc.msg})
        for index, line in enumerate(text.splitlines(), 1):
            categories = [word for word in ("TODO", "FIXME", "NOT_IMPLEMENTED", "미완료", "미구현", "SKIPPED", "BLOCKED", "MockTransport") if word in line]
            if categories:
                findings.append({"file": relative, "line": index, "categories": categories,
                                 "snippet": line.strip()[:180]})
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    result = {"commit": commit, "files": len(files), "symbols": len(symbols), "tables": tables,
              "parse_errors": parse_errors, "findings": findings,
              "limitations": "Static matching cannot establish dead code, runtime reachability or correctness. Test mocks are protocol fixtures, not claimed inference results."}
    directory = ROOT / "artifacts/v4"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "project-audit.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"files": len(files), "symbols": len(symbols), "parse_errors": len(parse_errors), "tables": len(tables)}))
    return result


if __name__ == "__main__":
    audit()
