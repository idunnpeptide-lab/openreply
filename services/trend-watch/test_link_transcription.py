import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess

from link_transcription import validate_social_url, transcribe_public_video


class LinkTranscriptionTests(unittest.TestCase):
    def test_supported_instagram_tiktok_and_youtube_video_links(self):
        cases = [
            ("https://www.instagram.com/reel/DbOQEKCuQHc/", "instagram"),
            ("https://instagram.com/p/DbOQEKCuQHc", "instagram"),
            ("https://www.tiktok.com/@creator/video/7383949200000000000", "tiktok"),
            ("https://vm.tiktok.com/ZMabcdef/", "tiktok"),
            ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "youtube"),
            ("https://youtu.be/dQw4w9WgXcQ", "youtube"),
            ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "youtube"),
            ("https://m.youtube.com/live/dQw4w9WgXcQ", "youtube"),
        ]
        for url, platform in cases:
            with self.subTest(url=url):
                self.assertEqual(validate_social_url(url)[0], platform)

    def test_rejects_ssrf_credentials_and_non_video_links(self):
        bad = [
            "http://instagram.com/reel/DbOQEKCuQHc/",
            "https://instagram.com.evil.test/reel/DbOQEKCuQHc",
            "https://127.0.0.1/video/7383949200000000000",
            "https://www.tiktok.com@evil.test/@a/video/7383949200000000000",
            "https://www.tiktok.com:444/@a/video/7383949200000000000",
            "https://www.instagram.com/accounts/login/",
            "file:///etc/passwd",
            "https://www.tiktok.com/@username",
            "https://youtube.com.evil.test/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/watch?v=not-a-valid-id",
            "https://www.youtube.com/playlist?list=PL123456789",
            "https://www.youtube.com@evil.test/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/short",
            "https://www.youtube.com:444/watch?v=dQw4w9WgXcQ",
        ]
        for url in bad:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    validate_social_url(url)

    def test_download_and_whisper_flow(self):
        def downloaded(command, **kwargs):
            out = command[command.index("--output") + 1].replace("%(ext)s", "mp4")
            file = Path(out)
            file.write_bytes(b"video bytes")
            return CompletedProcess(command, 0, stdout=str(file) + "\\n", stderr="")

        with (
            patch("link_transcription.subprocess.run", side_effect=downloaded) as execute,
            patch("link_transcription.metadata", return_value={"duration_seconds": 48}),
            patch("link_transcription.transcribe", return_value={
                "enabled": True, "text": "Sample transcript", "segments": [], "provider": "local-whisper"
            }) as whisper,
        ):
            result = transcribe_public_video("https://www.instagram.com/reel/DbOQEKCuQHc/")
        self.assertEqual(result["transcript"]["text"], "Sample transcript")
        self.assertEqual(result["platform"], "instagram")
        self.assertIn("--no-playlist", execute.call_args.args[0])
        self.assertTrue(whisper.called)

        with (
            patch("link_transcription.subprocess.run", side_effect=downloaded),
            patch("link_transcription.metadata", return_value={"duration_seconds": 32}),
            patch("link_transcription.transcribe", return_value={
                "enabled": True, "text": "YouTube transcript", "segments": [], "provider": "local-whisper"
            }),
        ):
            youtube_result = transcribe_public_video("https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual(youtube_result["platform"], "youtube")
        self.assertEqual(youtube_result["transcript"]["text"], "YouTube transcript")


if __name__ == "__main__":
    unittest.main()
