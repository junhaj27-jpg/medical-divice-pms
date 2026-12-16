import ast
import asyncio
import pytest
from llm.research.source_analyzer import analyze, answer_question, mermaid, Symbols
from llm.fault_tolerance.controls import CircuitBreaker, CircuitOpenError, RetryPolicy, retry


def test_ast_analysis_never_executes_source_and_cites_actual_symbols():
    visitor = Symbols("synthetic-danger.py")
    visitor.visit(
        ast.parse(
            'raise RuntimeError("must not execute")\nclass Example:\n def call(self):\n  return target()\n'
        )
    )
    assert visitor.symbols[0]["name"] == "Example"
    result = analyze("mini_transformer")
    assert result["source_executed"] is False
    answer = answer_question(result, "KV 캐시는 어느 클래스인가?")
    assert answer["evidence"] and all(row["file"] and row["line"] for row in answer["evidence"])
    assert "inferred" in mermaid(result)


def test_retry_idempotence_and_circuit_recovery():
    async def run():
        calls = 0

        async def failing():
            nonlocal calls
            calls += 1
            raise ConnectionError("synthetic")

        with pytest.raises(ConnectionError):
            await retry(failing, idempotent=False)
        assert calls == 1
        with pytest.raises(ConnectionError):
            await retry(failing, RetryPolicy(attempts=2, initial_delay=0), idempotent=True)
        assert calls == 3
        clock = [0.0]
        breaker = CircuitBreaker(failure_threshold=1, recovery_seconds=1, clock=lambda: clock[0])
        with pytest.raises(ConnectionError):
            await breaker.call(failing)
        with pytest.raises(CircuitOpenError):
            await breaker.call(failing)
        clock[0] = 2

        async def recovered():
            return "ok"

        assert await breaker.call(recovered) == "ok" and breaker.state == "CLOSED"

    asyncio.run(run())


def test_only_owned_process_is_stopped_and_restarted():
    from llm.fault_tolerance.supervisor import termination_experiment
    result = termination_experiment(lightweight=True)
    assert result["status"] == "VERIFIED" and result["recovered"]
    assert result["first_mode"] == "protocol_fixture"
