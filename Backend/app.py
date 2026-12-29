import os
from uuid import UUID

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from postgrest import APIError
from supabase import Client, create_client

load_dotenv()

app = Flask(__name__)

supabase_url = os.environ.get("SUPABASE_URL")
supabase_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY")
if not supabase_url or not supabase_key:
    raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be set")
supabase: Client = create_client(supabase_url, supabase_key)


@app.after_request
def allow_all_origins(response):
    # Open CORS as requested. This API has no authentication; caller-supplied IDs
    # are not proof of identity and cannot protect private records.
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response


def valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def api_error(error, status=500):
    return jsonify({"error": getattr(error, "message", str(error))}), status


@app.get("/")
def index():
    return jsonify({"service": "events-api", "status": "ok"})


@app.get("/api/events")
def list_events():
    try:
        result = supabase.table("events").select("*").execute()
        return jsonify(result.data)
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>")
def get_event(event_id):
    event_id = valid_uuid(event_id)
    if not event_id:
        return jsonify({"error": "event id must be a UUID"}), 400
    try:
        result = supabase.table("events").select("*").eq("id", event_id).limit(1).execute()
        if not result.data:
            return jsonify({"error": "event not found"}), 404
        return jsonify(result.data[0])
    except APIError as error:
        return api_error(error)


@app.post("/api/registrations")
def create_registration():
    payload = request.get_json(silent=True) or {}
    user_id = valid_uuid(payload.get("user_id"))
    event_id = valid_uuid(payload.get("event_id"))
    if not user_id or not event_id:
        return jsonify({"error": "user_id and event_id must be valid UUIDs"}), 400

    try:
        event_result = supabase.table("events").select("id,capacity,status").eq("id", event_id).limit(1).execute()
        if not event_result.data:
            return jsonify({"error": "event not found"}), 404
        event = event_result.data[0]
        if event.get("status", "").lower() not in ("open", "published", "active"):
            return jsonify({"error": "event is not open for registration"}), 409

        existing = supabase.table("registrations").select("id").eq("user_id", user_id).eq("event_id", event_id).limit(1).execute()
        if existing.data:
            return jsonify({"error": "user is already registered", "registration": existing.data[0]}), 409

        capacity = event.get("capacity")
        if capacity is not None:
            count = supabase.table("registrations").select("id", count="exact").eq("event_id", event_id).execute()
            if (count.count or 0) >= capacity:
                return jsonify({"error": "event is at capacity"}), 409

        created = supabase.table("registrations").insert({"user_id": user_id, "event_id": event_id}).execute()
        return jsonify(created.data[0]), 201
    except APIError as error:
        # A unique constraint on (user_id, event_id) is recommended to make this race-safe.
        return api_error(error, 409 if "duplicate" in getattr(error, "message", "").lower() else 500)


@app.get("/api/me/registrations")
def my_registrations():
    # No auth is configured, so user_id must be supplied and is not verified.
    user_id = valid_uuid(request.args.get("user_id"))
    if not user_id:
        return jsonify({"error": "provide a valid user_id query parameter"}), 400
    try:
        result = supabase.table("registrations").select("*, events(*)").eq("user_id", user_id).execute()
        return jsonify(result.data)
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>/registrations")
def event_registrations(event_id):
    event_id = valid_uuid(event_id)
    organizer_id = valid_uuid(request.args.get("organizer_id"))
    if not event_id or not organizer_id:
        return jsonify({"error": "event id and organizer_id must be valid UUIDs"}), 400
    try:
        event_result = supabase.table("events").select("id,organizer_id").eq("id", event_id).limit(1).execute()
        if not event_result.data:
            return jsonify({"error": "event not found"}), 404
        if event_result.data[0].get("organizer_id") != organizer_id:
            return jsonify({"error": "organizer_id does not match event organizer"}), 403
        result = supabase.table("registrations").select("*, users(id,email)").eq("event_id", event_id).execute()
        return jsonify(result.data)
    except APIError as error:
        return api_error(error)


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
