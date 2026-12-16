import contextvars
from contextlib import contextmanager
from opentelemetry.sdk.trace import TracerProvider, SpanProcessor

owner_var = contextvars.ContextVar("forge_trace_owner", default=None)
pending_var = contextvars.ContextVar("forge_trace_pending", default=None)


class DatabaseProcessor(SpanProcessor):
    def on_start(self, span, parent_context=None):
        pass

    def on_end(self, span):
        owner = owner_var.get()
        pending = pending_var.get()
        if not owner or pending is None:
            return
        parent = span.parent.span_id if span.parent else None
        pending.append(
            {
                "owner": owner,
                "mode": "measured",
                "trace_id": format(span.context.trace_id, "032x"),
                "span_id": format(span.context.span_id, "016x"),
                "parent_span_id": format(parent, "016x") if parent else None,
                "stage": span.name,
                "duration_ms": (span.end_time - span.start_time) / 1e6,
                "attributes": {
                    "start_ns": span.start_time,
                    "end_ns": span.end_time,
                    **{
                        k: v
                        for k, v in span.attributes.items()
                        if k in {"http.method", "http.status_code", "forge.stream", "forge.status"}
                    },
                },
            }
        )

    def shutdown(self):
        pass

    def force_flush(self, timeout_millis=30000):
        return True


provider = TracerProvider()
provider.add_span_processor(DatabaseProcessor())
tracer = provider.get_tracer("medllm-forge-v2")


def propagation_headers():
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

    carrier = {}
    TraceContextTextMapPropagator().inject(carrier)
    return carrier


@contextmanager
def stage(name):
    with tracer.start_as_current_span(name) as span:
        yield span


def traced(name):
    from functools import wraps

    def decorate(function):
        @wraps(function)
        def wrapper(*args, **kwargs):
            with stage(name):
                return function(*args, **kwargs)

        return wrapper

    return decorate


def flush_traces():
    from backend.app.repositories.db import Session
    from backend.app.models.advanced import RequestTrace

    rows = pending_var.get() or []
    if rows:
        with Session() as session:
            session.add_all(RequestTrace(**row) for row in rows)
            session.commit()


class TraceMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        owner_token = owner_var.set(None)
        pending_token = pending_var.set([])
        from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

        headers = {k.decode("latin1"): v.decode("latin1") for k, v in scope.get("headers", [])}
        from backend.app.security.auth import authenticate
        from fastapi import HTTPException

        try:
            owner_var.set(authenticate(headers.get("authorization", ""))["sub"])
        except HTTPException:
            pass
        context = TraceContextTextMapPropagator().extract(headers)
        try:
            with tracer.start_as_current_span("gateway", context=context) as span:
                span.set_attribute("http.method", scope["method"])

                async def wrapped(message):
                    if message["type"] == "http.response.start":
                        span.set_attribute("http.status_code", message["status"])
                        message["headers"] = list(message.get("headers", [])) + [
                            (b"x-trace-id", format(span.get_span_context().trace_id, "032x").encode())
                        ]
                    await send(message)

                await self.app(scope, receive, wrapped)
            try:
                flush_traces()
            except Exception:
                # Telemetry failure must not turn an already sent response into a second response.
                import logging

                logging.getLogger(__name__).warning("Trace persistence unavailable")
        finally:
            owner_var.reset(owner_token)
            pending_var.reset(pending_token)
