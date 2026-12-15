"""Spans reais do SDK OpenTelemetry, exportados por OTLP/HTTP."""

import os
from opentelemetry import trace
from opentelemetry.propagate import extract
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.sdk.trace.export import BatchSpanProcessor

PROVEDOR = TracerProvider(
    resource=Resource.create({"service.name": os.getenv("SD_SERVICO", "acmetech-testes")}),
    sampler=ParentBased(TraceIdRatioBased(float(os.getenv("SD_AMOSTRAGEM", "0.05")))),
)
if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    PROVEDOR.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(
        endpoint=os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"].rstrip("/") + "/v1/traces",
        timeout=2,
    ), max_queue_size=2048, schedule_delay_millis=1000))
TRACER = PROVEDOR.get_tracer("acmetech.sd", "1.2.0")


def span(nome, headers=None, kind=trace.SpanKind.INTERNAL):
    return TRACER.start_as_current_span(nome, context=extract(headers) if headers else None, kind=kind)
