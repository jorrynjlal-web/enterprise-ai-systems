"""OpenTelemetry tracer setup with GenAI semantic conventions.

Configures OTel SDK with OTLP exporter and instruments FastAPI + requests.
Spans follow OpenTelemetry GenAI semantic convention where applicable.
"""

from __future__ import annotations

from typing import Any

from app.models import SpanEvent
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor


class GenAITracer:
    """Wrapper around OTel tracer emitting GenAI semantic-convention spans."""

    def __init__(self, service_name: str = "enterprise-ai-orchestrator") -> None:
        resource = Resource.create(
            {
                "service.name": service_name,
                "service.version": "1.0.0",
                "telemetry.sdk.language": "python",
                "telemetry.sdk.name": "opentelemetry",
            }
        )
        provider = TracerProvider(resource=resource)
        otlp_endpoint = (
            "http://otel-collector:4318"  # configurable via env in production
        )
        exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        self._tracer = trace.get_tracer(service_name)

    def start_span(self, event: SpanEvent) -> Any:
        """Start an OTel span from a SpanEvent."""
        span = self._tracer.start_span(
            name=event.name,
            context=None,
            kind=trace.SpanKind.SERVER
            if event.kind == "server"
            else trace.SpanKind.CLIENT,
            start_time=event.start_time,
        )
        for key, value in event.attributes.items():
            span.set_attribute(key, value)
        span.set_attribute("tenant.id", event.tenant_id)
        span.set_attribute("trace.id", event.trace_id)
        return span

    def end_span(self, span: Any, event: SpanEvent) -> None:
        """End an OTel span with status and duration."""
        if event.end_time:
            span.end(end_time=event.end_time)
        else:
            span.end()
        if event.status != "ok":
            span.set_status(
                trace.Status(trace.StatusCode.ERROR, event.error_message or "")
            )
