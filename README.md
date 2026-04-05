# ML Service (Flask)

This service provides Smart Planner APIs under `/api/ml/*` and is designed to run separately from the PHP backend.

## Setup

```bash
cd ml_service
pip install -r requirements.txt
```

Create environment values from `.env.example`.

## Run

```bash
python app.py
```

By default:
- host: `0.0.0.0`
- port: `5001`
- debug: `false`

Configure with:
- `ML_HOST`
- `ML_PORT`
- `ML_DEBUG`

## Security (Recommended)

Set `ML_API_KEY` in ML service and backend (`ML_API_KEY`) to restrict access.
Backend sends the key as `X-ML-API-KEY`.

## CORS

Use `ML_ALLOWED_ORIGINS` (comma-separated list) for direct browser calls.
For backend-only usage, you can keep this restricted to backend origin.

## Health

- `GET /api/ml/health`
