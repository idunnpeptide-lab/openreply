import base64
import unittest
from unittest.mock import patch
from pathlib import Path
from upload_transcription import (
    decode_mcp_media, validate_filename, transcribe_uploaded_media, MAX_UPLOAD_BYTES,
)


class UploadedMediaTranscriptionTests(unittest.TestCase):
    def test_allowed_video_and_audio_files(self):
        for file in ("sample.mp4", "clip.mov", "audio.m4a", "video.webm", "voice.wav"):
            with self.subTest(file=file):
                self.assertEqual(validate_filename(file)[0], file)

    def test_rejects_traversal_and_executables(self):
        for file in ("../video.mp4", "/tmp/file.mov", "C:\\bad.mp4", "run.exe",
                     ".mp4", "name;echo.mp4", "bad file.mp4", "é.mp4"):
            with self.subTest(file=file):
                with self.assertRaises(ValueError):
                    validate_filename(file)

    def test_mcp_small_file_base64_and_limits(self):
        content = b"test media"
        self.assertEqual(decode_mcp_media("clip.mp4", base64.b64encode(content).decode()), content)
        for text in ("invalid!!", "", base64.b64encode(b"a" * (8 * 1024 * 1024 + 1)).decode()):
            with self.assertRaises(ValueError):
                decode_mcp_media("clip.mp4", text)

    def test_transcribe_uploaded_media_without_network(self):
        with patch("upload_transcription.metadata", return_value={"duration_seconds": 55.0}), \
             patch("upload_transcription.transcribe", return_value={
                 "enabled": True, "text": "spoken words", "language": "en",
                 "segments": [{"start": 0, "end": 2, "text": "spoken words"}],
                 "provider": "local-whisper",
             }) as transcribe:
            result = transcribe_uploaded_media("clip.mp4", b"fake media bytes")
        self.assertEqual(result["platform"], "upload")
        self.assertEqual(result["transcript"]["text"], "spoken words")
        self.assertEqual(result["duration_seconds"], 55)
        self.assertTrue(transcribe.called)

    def test_rejects_oversized_and_long_audio(self):
        with self.assertRaises(ValueError):
            transcribe_uploaded_media("clip.mp4", b"")
        with patch("upload_transcription.metadata", return_value={"duration_seconds": 999}):
            with self.assertRaises(RuntimeError):
                transcribe_uploaded_media("clip.mp4", b"video")

if __name__ == "__main__":
    unittest.main()
