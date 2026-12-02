"""Tests for Trend Watch transcription provider selection and local fallback."""
import sys
import wave
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import analyzer


class TranscriptionFallbackTests(unittest.TestCase):
    def test_installed_pyav_can_decode_real_wav(self):
        """No mocked audio decoder: catches PyAV metadata_errors API regression."""
        from faster_whisper.audio import decode_audio

        with tempfile.TemporaryDirectory() as temp:
            audio_path = Path(temp) / "sample.wav"
            with wave.open(str(audio_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b"\\x00\\x00" * 16000)

            samples = decode_audio(str(audio_path))
            self.assertGreater(len(samples), 0)

    def test_local_whisper_when_no_api_credentials(self):
        class FakeSegment:
            def __init__(self, start, end, text):
                self.start, self.end, self.text = start, end, text

        class FakeWhisperModel:
            def __init__(self, model_name, **kwargs):
                self.model_name = model_name
                self.kwargs = kwargs

            def transcribe(self, audio_path, **kwargs):
                return (
                    iter([
                        FakeSegment(0.0, 1.25, " Hello"),
                        FakeSegment(1.25, 2.5, " world!"),
                    ]),
                    types.SimpleNamespace(language="en"),
                )

        fake_module = types.ModuleType("faster_whisper")
        fake_module.WhisperModel = FakeWhisperModel

        with tempfile.TemporaryDirectory() as temp:
            output_dir = Path(temp)
            def stub_extract_audio(_video, destination):
                destination.write_bytes(b"fake audio")

            with (
                patch.object(analyzer, "GROQ_API_KEY", ""),
                patch.object(analyzer, "OPENAI_API_KEY", ""),
                patch.object(analyzer, "DATA_DIR", output_dir),
                patch.object(analyzer, "extract_audio", stub_extract_audio),
                patch.dict(sys.modules, {"faster_whisper": fake_module}),
            ):
                result = analyzer.transcribe(output_dir / "video.mp4", output_dir)

            self.assertTrue(result["enabled"])
            self.assertEqual(result["provider"], "local-whisper")
            self.assertEqual(result["language"], "en")
            self.assertEqual(result["text"], "Hello world!")
            self.assertEqual(result["segments"], [
                {"start": 0.0, "end": 1.25, "text": "Hello"},
                {"start": 1.25, "end": 2.5, "text": "world!"},
            ])


    def test_scene_extraction_returns_empty_when_ffmpeg_finds_no_frames(self):
        """A static clip with no scene-change frames should use uniform fallback."""
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "static.mp4"
            output = Path(temp) / "frames"
            video.write_bytes(b"video placeholder")
            failed = types.SimpleNamespace(returncode=1, stderr="No filtered frames for output stream")
            with patch.object(analyzer.subprocess, "run", return_value=failed):
                frames = analyzer.extract_scene_frames(video, output)
            self.assertEqual(frames, [])


if __name__ == "__main__":
    unittest.main()
