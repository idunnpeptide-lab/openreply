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


    def test_selected_reel_ignores_expired_cdn_and_keeps_analysis_shape(self):
        import tempfile
        from analyzer import analyze
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            def download(link, directory):
                self.assertEqual(link, "https://www.instagram.com/reel/DgIGezYxhJ2/")
                file = directory / "source.mp4"
                file.write_bytes(b"fresh video")
                return "instagram", link, file, 6.0
            transcript = {"text": "Test speech", "language": "en", "segments": [{"start": 0, "end": 1, "text": "Test speech"}]}
            frames = [{"source": "scene-change"}] * 3
            with (
                patch("analyzer.workdir", return_value=out),
                patch("link_transcription.download_public_video", side_effect=download) as resolver,
                patch("analyzer.download_video") as cdn,
                patch("analyzer.metadata", return_value={"duration_seconds": 6}),
                patch("analyzer.extract_scene_frames", return_value=frames),
                patch("analyzer.extract_hook_frames", return_value=[]),
                patch("analyzer.transcribe", return_value=transcript),
                patch("analyzer.ai_breakdown", return_value=None),
            ):
                result = analyze("workspace", "DgIGezYxhJ2", {"video_url": "https://cdn.invalid/expired.mp4"}, "https://cdn.invalid/also-expired.mp4")
            resolver.assert_called_once()
            cdn.assert_not_called()
            self.assertEqual(result["transcript"], transcript)
            self.assertEqual(result["frames"], frames)
            self.assertEqual((out / "video.mp4").read_bytes(), b"fresh video")

    def test_selected_reel_rejects_invalid_shortcode(self):
        from analyzer import analyze
        with patch("analyzer.workdir", return_value=Path(".")), patch("link_transcription.download_public_video") as resolver:
            with self.assertRaises(ValueError):
                analyze("workspace", "../bad", {}, None)
            resolver.assert_not_called()


if __name__ == "__main__":
    unittest.main()
