import uuid
import threading
from flask import Blueprint, request, jsonify

yt_api = Blueprint('yt_api', __name__)
active_jobs = {}

@yt_api.route("/yt-download", methods=["POST"])
def initiate_download():
    from .tasks import process_video_download  # Deferred import to avoid circular dependencies
    
    data = request.get_json() or {}

    if 'url' not in data:
        return jsonify({"error": "Missing required field 'url' in request payload"}), 400

    url = data['url']
    if "youtu" not in url:
        return jsonify({"error": "Invalid or unsupported target domain context. YouTube link required."}), 400

    download_type = data.get('type', 'video')
    allow_playlist = data.get('playlist', 'n')
    job_id = str(uuid.uuid4())

    active_jobs[job_id] = {"status": "processing"}

    worker = threading.Thread(
        target=process_video_download,
        args=(job_id, url, download_type, allow_playlist, active_jobs),
        daemon=True
    )
    worker.start()

    return jsonify({"status": "started", "job_id": job_id}), 202

@yt_api.route("/status/<job_id>", methods=["GET"])
def fetch_job_status(job_id: str):
    job = active_jobs.get(job_id)
    if not job:
        return jsonify({"error": f"Job lookup failure. ID '{job_id}' not found."}), 404
    return jsonify(job)
