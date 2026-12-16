import ast
import difflib
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
from rag.retrieval import bm25


def locate_target(target):
    root = Path(__file__).resolve().parents[2]
    if target == "mini_transformer":
        return root / "llm/custom_model", "local-project"
    if target == "backend":
        return root / "backend", "local-project"
    if target == "custom_engine":
        return root / "llm/inference_engine", "local-project"
    if target not in {"vllm", "transformers", "peft", "trl"}:
        raise ValueError("Only installed approved frameworks and local project targets supported")
    try:
        distribution = importlib.metadata.distribution(target)
    except importlib.metadata.PackageNotFoundError:
        return None, None
    # Metadata lookup locates source without importing or executing the package.
    return Path(distribution.locate_file(target)), distribution.version


class Symbols(ast.NodeVisitor):
    def __init__(self, path):
        self.path, self.scope, self.symbols, self.dependencies = path, [], [], []

    def _symbol(self, node, kind):
        name = ".".join([*self.scope, node.name])
        complexity = 1 + sum(
            isinstance(
                child,
                (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension),
            )
            for child in ast.walk(node)
        )
        complexity += sum(len(child.values) - 1 for child in ast.walk(node) if isinstance(child, ast.BoolOp))
        self.symbols.append(
            {
                "file": self.path,
                "name": name,
                "kind": kind,
                "line": node.lineno,
                "end_line": node.end_lineno,
                "docstring": ast.get_docstring(node),
                "complexity_approximation": complexity,
                "bases": [ast.unparse(base) for base in node.bases] if isinstance(node, ast.ClassDef) else [],
            }
        )
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_ClassDef(self, node):
        self._symbol(node, "class")

    def visit_FunctionDef(self, node):
        self._symbol(node, "function")

    def visit_AsyncFunctionDef(self, node):
        self._symbol(node, "async_function")

    def visit_Import(self, node):
        self.dependencies.extend(
            {
                "file": self.path,
                "line": node.lineno,
                "kind": "import",
                "target": alias.name,
                "resolution": "static syntax",
            }
            for alias in node.names
        )

    def visit_ImportFrom(self, node):
        self.dependencies.append(
            {
                "file": self.path,
                "line": node.lineno,
                "kind": "import",
                "target": "." * node.level + (node.module or ""),
                "resolution": "static syntax",
                "names": [alias.name for alias in node.names],
            }
        )

    def visit_Call(self, node):
        self.dependencies.append(
            {
                "file": self.path,
                "line": node.lineno,
                "kind": "call",
                "caller": ".".join(self.scope),
                "target": ast.unparse(node.func)[:256],
                "resolution": "inferred syntax; runtime dispatch unresolved",
            }
        )
        self.generic_visit(node)


def analyze(target="mini_transformer", max_files=200, max_bytes=8 * 1024 * 1024):
    if not 1 <= max_files <= 1000 or not 1 <= max_bytes <= 32 * 1024 * 1024:
        raise ValueError("Bounded source-analysis budget required")
    root, version = locate_target(target)
    if root is None or not root.is_dir():
        return {
            "status": "BLOCKED",
            "target": target,
            "reason": "Package source is not installed",
            "symbols": [],
            "dependencies": [],
        }
    root = root.resolve()
    paths = []
    for directory, children, files in os.walk(root, followlinks=False):
        children[:] = sorted(name for name in children if name not in {"__pycache__", ".git", "node_modules"})
        paths.extend(Path(directory) / name for name in sorted(files) if name.endswith(".py"))
    symbols, dependencies, manifest, errors, total = [], [], [], [], 0
    for path in paths[:max_files]:
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or path.stat().st_size > 2 * 1024 * 1024:
            continue
        raw = path.read_bytes()
        if total + len(raw) > max_bytes:
            break
        total += len(raw)
        relative = path.relative_to(root).as_posix()
        try:
            text = raw.decode("utf-8-sig")
            visitor = Symbols(str(resolved))
            visitor.visit(ast.parse(text))
            symbols.extend(visitor.symbols)
            dependencies.extend(visitor.dependencies)
            manifest.append(
                {
                    "file": relative,
                    "path": str(resolved),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "bytes": len(raw),
                }
            )
        except (SyntaxError, UnicodeDecodeError) as exc:
            errors.append({"file": relative, "error": type(exc).__name__})
    return {
        "status": "VERIFIED",
        "target": target,
        "version": "source-sha256:"
        + hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
        if version == "local-project"
        else version,
        "root": str(root),
        "files": manifest,
        "symbols": symbols,
        "dependencies": dependencies,
        "parse_errors": errors,
        "budget_limited": len(manifest) < len(paths),
        "source_executed": False,
        "complexity_scope": "approximate syntactic branches; nested definitions may contribute",
    }


def mermaid(result, max_edges=40):
    lines = ["graph LR"]
    edges = result.get("dependencies", [])[:max_edges]

    def label(value):
        return re.sub(r"[^\w./: -]", "_", str(value))[:100]

    for index, edge in enumerate(edges):
        lines.append(
            f'  A{index}["{label(edge.get("caller") or Path(edge["file"]).name)}"] -->|{edge["kind"]}: inferred| B{index}["{label(edge["target"])}"]'
        )
    return "\n".join(lines)


def answer_question(result, question, top_k=5):
    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be 1..20")
    symbols = result.get("symbols", [])
    # Add deterministic bilingual terms to retrieve actual code evidence.
    terms = (
        question
        + " "
        + " ".join(
            value
            for key, value in {
                "캐시": "cache KVCache",
                "스케줄": "scheduler schedule",
                "요청": "request",
                "샘플": "sample sampling",
                "스트리밍": "stream streaming",
                "모델": "model ModelRunner MiniTransformer",
            }.items()
            if key in question
        )
    )
    scores = bm25(
        terms, [row["name"] + " " + (row["docstring"] or "") + " " + row["file"] for row in symbols]
    )
    ranked = sorted(zip(symbols, scores), key=lambda item: item[1], reverse=True)
    evidence = [{**row, "score": score} for row, score in ranked[:top_k] if score > 0]
    return {
        "status": "VERIFIED" if evidence else "INSUFFICIENT_EVIDENCE",
        "evidence": evidence,
        "answer": "\n".join(f"{row['name']} ({row['file']}:{row['line']})" for row in evidence),
        "answer_type": "source-grounded extractive symbol references; no invented execution relationships",
    }


def compare_manifests(before, after):
    left = {row["file"]: row["sha256"] for row in before.get("files", [])}
    right = {row["file"]: row["sha256"] for row in after.get("files", [])}
    return {
        "added": sorted(right.keys() - left.keys()),
        "removed": sorted(left.keys() - right.keys()),
        "changed": sorted(key for key in left.keys() & right.keys() if left[key] != right[key]),
    }


def source_diff(before_text, after_text):
    if max(len(before_text), len(after_text)) > 2 * 1024 * 1024:
        raise ValueError("Diff input exceeds size limit")
    return "\n".join(
        difflib.unified_diff(
            before_text.splitlines(), after_text.splitlines(), fromfile="before", tofile="after", lineterm=""
        )
    )
