# Events API (Render)

Flask API backed by Supabase. Render deploys this folder as a Python web service.

## Deploy on Render

1. Push the `Backend` folder to a Git repository.
2. In Render, create a **Blueprint** and select the repository. `render.yaml` defines the web service.
3. Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in the service environment when prompted. Use the Supabase publishable/anon key only; never put a service-role key in a public API.
4. Deploy. Render installs `requirements.txt` and starts `gunicorn app:app`. The `/` route is the health check.

For a normal Web Service instead of a Blueprint, use:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Health check path: `/`

## Run locally

Create a virtual environment, install requirements, copy `.env.example` to `.env`, and fill in the Supabase values. Then run `python app.py`.

## Routes

- `GET /api/events`
- `GET /api/events/<event_id>`
- `POST /api/registrations` with JSON `{ "user_id": "...", "event_id": "..." }`
- `GET /api/me/registrations?user_id=<uuid>`
- `GET /api/events/<event_id>/registrations?organizer_id=<uuid>`

CORS is open to all origins. This project intentionally has no authentication, so caller-supplied user and organizer IDs are not verified identities.
