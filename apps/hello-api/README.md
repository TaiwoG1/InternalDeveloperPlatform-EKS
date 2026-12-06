# hello-api

The reference service for the golden path. It is a small FastAPI application with
Prometheus metrics, OpenTelemetry traces and two synthetic endpoints that the
benchmark scripts use.

| Route | Purpose |
| --- | --- |
| `/` | Returns the service and pod name |
| `/healthz` and `/readyz` | Liveness and readiness probes |
| `/metrics` | Prometheus exposition format |
| `/work?ms=100` | Burns CPU for the requested milliseconds, capped at 5000 |
| `/work?fail=0.2` | Returns a 500 for the given share of requests when `ENABLE_FAULTS=true` |

Run it locally:

```
pip install -r requirements.txt
uvicorn app.main:app --port 8080
```

Run the unit tests:

```
python3 -m pytest tests -q
```
