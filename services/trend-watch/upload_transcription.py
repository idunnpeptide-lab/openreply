"""Authenticated, bounded user-uploaded video/audio transcription.

The bytes never execute; ffprobe/ffmpeg parse user-provided media in a temporary
directory. Do not retain video bytes after Whisper processing. Persist transcript
only in the workspace-scoped tw_link_transcriptions table.
"""
import base64
import binascii
import re
import tempfile
from pathlib import Path

from analyzer import DATA_DIR, metadata, transcribe

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
ALLOWED_EXTENSIONS = {"mp4", "mov", "m4v", "webm", "mkv", "mp3", "m4a", "wav", "aac"}
SAFE_FILENAME = re.compile(r"^[A-Za-z0-9._-]{1,120}$")


def validate_filename(filename: str) -> tuple[str, str]:
    if not filename or not SAFE_FILENAME.fullmatch(filename) or filename.startswith("."):
        raise ValueError("Use a filename with ASCII letters, numbers, dashes, underscores or dots")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Supported file formats: MP4, MOV, M4V, WEBM, MKV, MP3, M4A, WAV, AAC")
    return filename, extension


def decode_mcp_media(filename: str, data_base64: str) -> bytes:
    validate_filename(filename)
    if not isinstance(data_base64, str) or len(data_base64) > (12 * 1024 * 1024):
        raise ValueError("MCP inline upload limit is 8 MiB. Use the ReplyHalo web upload for larger files.")
    try:
        payload = base64.b64decode(data_base64, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("Invalid base64 video/audio file") from error
    if not payload or len(payload) > 8 * 1024 * 1024:
        raise ValueError("MCP inline upload limit is 8 MiB")
    return payload


def transcribe_uploaded_media(filename: str, content: bytes) -> dict:
    _, ext = validate_filename(filename)
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("File must be between 1 byte and 50 MiB")
    with tempfile.TemporaryDirectory(prefix="tw-media-upload-", dir=str(DATA_DIR)) as temp:
        directory = Path(temp)
        video = directory / ("upload." + ext)
        video.write_bytes(content)
        # ffprobe will reject invalid containers regardless of extension.
        details = metadata(video)
        duration = float(details.get("duration_seconds") or 0)
        if duration <= 0 or duration > 600:
            raise RuntimeError("Video/audio duration must be between 1 second and 10 minutes.")
        transcript = transcribe(video, directory)
        return {
            "platform": "upload",
            "source_url": "upload://" + filename,
            "filename": filename,
            "duration_seconds": duration,
            "transcript": transcript,
        }
