from email.message import EmailMessage
import os
from pathlib import Path
import re
import smtplib
import sys
import yt_dlp
import subprocess

EMAIL_TO = "allegedbanana@gmail.com"
DOWNLOAD_DESTINATION = Path("/media/youtube")
COOKIES_FILE = Path(os.path.expanduser("~/cookies.txt"))
MAIL_BINARY = "/usr/bin/mail"

def send_notification_email(subject: str, body: str) -> None:
    try:
        subprocess.run(
            [MAIL_BINARY, "-v", "-s", subject, EMAIL_TO],
            input=body,
            text=True,
            capture_output=True,
            check=True
        )
    except Exception as e:
        print(f"[Error] Local mail payload drop failed: {e}", file=sys.stderr)
        
def sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|（）()［］【】「」『』‘’“”¡!¿?：;，、—–…·•%#@+=&$^]', '', filename)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return re.sub(r'\s*-\s*', ' - ', cleaned)

def _get_yt_dlp_options(download_type: str, allow_playlist: str) -> dict:
    selected_format = (
        "bestaudio" if download_type == "audio"
        else "bestvideo[height<=720]+bestaudio/best[height<=720]"
    )
    ydl_opts = {
        'format': selected_format,
        'outtmpl': str(DOWNLOAD_DESTINATION / '%(channel)s %(title)s.%(ext)s'),
        'noplaylist': allow_playlist == 'n',
        'quiet': True,
        'no_warnings': True,
    }
    if COOKIES_FILE.exists():
        ydl_opts['cookies'] = str(COOKIES_FILE)
    return ydl_opts

def _fetch_video_title(ydl: yt_dlp.YoutubeDL, url: str) -> str:
    try:
        pre_info = ydl.extract_info(url, download=False)
        if pre_info:
            return pre_info.get('title', 'Unknown Title')
    except Exception as e:
        print(f"[Warning] Could not extract pre-download metadata: {e}")
    return "Unknown Title"

def _clean_downloaded_files(ydl: yt_dlp.YoutubeDL, download_info: dict) -> None:
    if not download_info:
        return
    entries = download_info.get('entries', [download_info]) if 'entries' in download_info else [download_info]
    for item in entries:
        if not item:
            continue
        requested = item.get('requested_downloads', [])
        file_path = Path(requested[0].get('filepath')) if requested else Path(ydl.prepare_filename(item))
        if file_path.exists():
            cleaned_name = sanitize_filename(file_path.name)
            if file_path.name != cleaned_name:
                file_path.rename(file_path.with_name(cleaned_name))

def process_video_download(job_id: str, url: str, download_type: str, allow_playlist: str, jobs_store: dict) -> None:
    video_title = "Unknown Title"
    try:
        DOWNLOAD_DESTINATION.mkdir(parents=True, exist_ok=True)
        ydl_opts = _get_yt_dlp_options(download_type, allow_playlist)

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            video_title = _fetch_video_title(ydl, url)
            download_info = ydl.extract_info(url, download=True)
            if video_title == "Unknown Title" and download_info:
                video_title = download_info.get('title', 'Unknown Title')
            _clean_downloaded_files(ydl, download_info)

        jobs_store[job_id] = {
            "status": "success",
            "output": f"Successfully completed {download_type} download pipeline."
        }
    except yt_dlp.utils.DownloadError as de:
        jobs_store[job_id] = {"status": "error", "error": "Media download engine failed.", "details": str(de)}
    except Exception as e:
        jobs_store[job_id] = {"status": "error", "error": "Unexpected processing failure.", "details": str(e)}

    send_notification_email(
        subject=f"yt-dlp pipeline alert: {video_title}",
        body=f"Job ID: {job_id}\nStatus: {jobs_store[job_id]['status']}"
    )
