"""Local research patch only. Never modifies installed packages or submits a PR."""

import difflib
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import time


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    root = Path("research/open_source")
    distribution = importlib.metadata.distribution("transformers")
    version = distribution.version
    source = Path(distribution.locate_file("transformers/generation/streamers.py"))
    original = source.read_text(encoding="utf-8")
    marker = (
        "        super().__init__(tokenizer, skip_prompt, **decode_kwargs)\n        self.text_queue = Queue()"
    )
    if original.count(marker) != 1:
        raise ValueError("Installed source differs from the reviewed patch anchor; manual review required")
    replacement = (
        "        if timeout is not None and (not math.isfinite(timeout) or timeout < 0):\n"
        '            raise ValueError("timeout must be finite and non-negative, or None")\n' + marker
    )
    patched = original.replace("import asyncio\n", "import asyncio\nimport math\n", 1).replace(
        marker, replacement, 1
    )
    upstream = root / "upstream" / f"transformers-{version}-streamers.py"
    candidate = root / "patches" / f"transformers-{version}-streamers.py"
    upstream.write_text(original, encoding="utf-8")
    candidate.write_text(patched, encoding="utf-8")
    diff = "".join(
        difflib.unified_diff(
            original.splitlines(True),
            patched.splitlines(True),
            fromfile="a/src/transformers/generation/streamers.py",
            tofile="b/src/transformers/generation/streamers.py",
        )
    )
    (root / "patches" / "streamer-timeout-validation.patch").write_text(diff, encoding="utf-8")
    for file in distribution.files or []:
        if str(file).replace("\\", "/").endswith("/LICENSE"):
            license_path = Path(distribution.locate_file(file))
            if license_path.is_file():
                (root / "upstream" / "TRANSFORMERS_LICENSE").write_bytes(license_path.read_bytes())
                break
    before = load_module(upstream, "forge_upstream_streamers")
    after = load_module(candidate, "forge_candidate_streamers")

    class TokenizerFixture:
        def decode(self, ids, **kwargs):
            return "synthetic"

    def check(module):
        invalid = []
        for timeout in (-1.0, float("nan"), float("inf")):
            try:
                module.TextIteratorStreamer(TokenizerFixture(), timeout=timeout)
                invalid.append(False)
            except ValueError:
                invalid.append(True)
        streamer = module.TextIteratorStreamer(TokenizerFixture(), timeout=0.1)
        streamer.on_finalized_text("synthetic", stream_end=True)
        assert list(streamer) == ["synthetic"]
        durations = []
        for _ in range(5):
            start = time.perf_counter()
            for _ in range(1000):
                module.TextIteratorStreamer(TokenizerFixture(), timeout=0.1)
            durations.append(time.perf_counter() - start)
        return {
            "invalid_timeout_rejected_at_construction": invalid,
            "valid_stream_queue_behavior": "VERIFIED",
            "constructor_1000_calls_s": durations,
        }

    results = {
        "framework": "transformers",
        "installed_version": version,
        "upstream_sha256": hashlib.sha256(original.encode()).hexdigest(),
        "before": check(before),
        "after": check(after),
        "installed_source_modified": False,
        "public_pr_submitted": False,
        "scope": "local narrow behavior reproduction and smoke tests; full upstream suite not run",
    }
    assert results["before"]["invalid_timeout_rejected_at_construction"] == [False] * 3
    assert results["after"]["invalid_timeout_rejected_at_construction"] == [True] * 3
    (root / "benchmarks" / "timeout-validation.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    (root / "reports" / "TIMEOUT_VALIDATION.md").write_text(
        "# Transformers timeout 검증 연구\n\n설치된 "
        + version
        + " 소스를 로컬 복사해 재현했습니다. 음수/NaN/무한 timeout이 constructor를 통과해 이후 queue 단계에서 오류가 발생하거나 대기할 위험을 초기 검증으로 바꿨습니다. 정상 queue 동작은 동일했습니다.\n\n"
        "설치본은 변경하지 않았습니다. upstream 전체 테스트는 미실행이며, 외부 PR을 제출하지 않았습니다. 생성자 시간은 raw 반복값만 제공하며 속도 향상을 주장하지 않습니다.\n\n```json\n"
        + json.dumps(results, indent=2)
        + "\n```\n",
        encoding="utf-8",
    )
    (root / "reports" / "PR_DRAFT.md").write_text(
        "# Local draft: validate TextIteratorStreamer timeout at initialization\n\nReject negative and non-finite timeouts with an actionable error before queue operations. Preserve None and finite non-negative timeouts.\n\nValidation: local reproduction against installed Transformers "
        + version
        + "; valid stream queue smoke and constructor timing samples. Full upstream tests remain required. No PR submitted.\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "framework": "transformers",
                "version": version,
                "before_rejected": results["before"]["invalid_timeout_rejected_at_construction"],
                "after_rejected": results["after"]["invalid_timeout_rejected_at_construction"],
                "submitted": False,
            }
        )
    )
    return results


if __name__ == "__main__":
    main()
