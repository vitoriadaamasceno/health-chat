"""Cobertura de app.services.observability.trace_step."""
import logging

from app.services.services_of_chat.observability import current_trace_id, trace_step


def test_trace_step_ok(caplog):
    caplog.set_level(logging.INFO, logger="app.observability")
    with trace_step("etapa", q="x" * 200) as span:
        span.set_output(answer="y")
        assert current_trace_id() is not None
    assert any("status=ok" in r.message for r in caplog.records)


def test_trace_step_error(caplog):
    caplog.set_level(logging.ERROR, logger="app.observability")
    try:
        with trace_step("falha", input_a=1):
            raise ValueError("boom")
    except ValueError:
        pass
    assert any("status=error" in r.message for r in caplog.records)


def test_trace_step_nested():
    with trace_step("outer") as s1:
        outer = s1.trace_id
        with trace_step("inner") as s2:
            assert s2.trace_id == outer
