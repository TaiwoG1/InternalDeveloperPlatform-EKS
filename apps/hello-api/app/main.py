"""Reference service for the Launchpad golden path.

It exposes health probes, Prometheus metrics, OpenTelemetry traces and two
synthetic endpoints that the benchmark tooling uses to generate CPU load and
controlled errors.
"""

import os
import random
import time

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.work import burn_cpu, parse_burn_ms, parse_fail_rate, should_fail

SERVICE_NAME = os.getenv("SERVICE_NAME", "hello-api")
POD_NAME = os.getenv("POD_NAME", "local")
FAULTS_ENABLED = os.getenv("ENABLE_FAULTS", "false").lower() == "true"

REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled, by method, route and status code.",
    ["method", "route", "status"],
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

app = FastAPI(title=SERVICE_NAME, docs_url=None, redoc_url=None)

if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE_NAME}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, excluded_urls="healthz,readyz,metrics")


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route is not None else "unmatched"
        if path not in ("/metrics", "/healthz", "/readyz"):
            LATENCY.labels(request.method, path).observe(time.perf_counter() - started)
            REQUESTS.labels(request.method, path, str(status)).inc()


@app.get("/")
async def index():
    return {"service": SERVICE_NAME, "pod": POD_NAME}


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


@app.get("/readyz")
async def readyz():
    return {"status": "ready"}


@app.get("/work")
async def work(ms: str = "50", fail: str = "0"):
    """Burn CPU for a bounded time. With faults enabled, fail at the requested rate."""
    if FAULTS_ENABLED and should_fail(parse_fail_rate(fail), random.random()):
        return JSONResponse({"error": "injected"}, status_code=500)
    loops = burn_cpu(parse_burn_ms(ms))
    return {"pod": POD_NAME, "loops": loops}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
