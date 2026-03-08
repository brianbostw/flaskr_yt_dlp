import os
import subprocess
import threading 
import uuid
import os
import json
import yt_dlp
import html

from flask import Flask, request, jsonify

email_config = {
  "to": "allegedbanana@gmail.com"
}

def email(to, subject, body):
    os.system('echo "{body}" | mail -s "{subject}" "{to}"'.format(to=to, subject=subject, body=body))

def create_app(test_config=None):
    # Create and configure the app
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY='dev',
        DATABASE=os.path.join(app.instance_path, 'flaskr.sqlite'),
    )

    jobs = {}
    info = None

    if test_config is None:
        app.config.from_pyfile('config.py', silent=True)
    else:
        app.config.from_mapping(test_config)

    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    def run_yt_dlp_job(job_id, url, type):
        try:
            result = subprocess.run(
                ['bash', '-c', f'source ./.bashrc.d/yt-dlp && yt_dlp_auto -u "{url}" -t {type}'],
                capture_output=True,
                text=True,
                executable='/usr/local/bin/bash'
            )

            ydl_opts = {}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
              info = ydl.extract_info(url, download=False)

            if result.returncode == 0:
              # Split stdout into lines
              lines = result.stdout.strip().splitlines()
              total_lines = len(lines)

              if total_lines > 20:
                  # Truncate to first 10 + last 10
                  truncated_output = lines[-10:]
              else:
                  truncated_output = result.stdout.strip()

              jobs[job_id] = {
                  "status": "success",
                  "output": truncated_output
              } 
          
            else:
                jobs[job_id] = {
                    "status": "error",
                    "error": "yt-dlp failed",
                    "stderr": result.stderr
                }
        except Exception as e:
            jobs[job_id] = {
                "status": "error",
                "error": str(e)
            }

        email(email_config['to'], 'yt-dlp, ' + info.get('title'), jobs[job_id]['status'])

    @app.route("/yt-download", methods=["POST"])
    def yt_download():
        data = request.get_json()

        if not data or 'url' not in data:
            return jsonify({"error": "Missing 'url' in request"}), 400

        url = data['url']
        if "youtu" not in url:
            return jsonify({"error": "Invalid YouTube URL"}), 400

        job_id = str(uuid.uuid4())
        jobs[job_id] = {"status": "processing"}

        thread = threading.Thread(target=run_yt_dlp_job, args=(job_id, url, data['type']))
        thread.start()

        return jsonify({"status": "started", "job_id": job_id}), 202

    @app.route("/status/<job_id>")
    def job_status(job_id):
        job = jobs.get(job_id)
        if not job:
            return jsonify({"error": "Invalid job ID"}), 404
        return jsonify(job)

    return app
