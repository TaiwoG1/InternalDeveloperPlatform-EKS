# ${{ values.name }}

${{ values.description }}

Owned by `${{ values.team }}`. The service exposes `/healthz`, `/readyz` and `/metrics`.
Pushes to `main` run the tests and publish an image to the platform registry.

Run it locally:

```
pip install -r requirements.txt
uvicorn app.main:app --port 8080
```
