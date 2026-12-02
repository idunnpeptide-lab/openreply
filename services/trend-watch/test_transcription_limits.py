import unittest
from unittest.mock import patch
from fastapi import HTTPException

import app


class TranscriptionLimitTests(unittest.TestCase):
    def test_allows_requests_below_configured_limits(self):
        with (
            patch.object(app, 'execute') as execute,
            patch.object(app, 'query_one', side_effect=[{'count': 59}, {'count': 4}]),
        ):
            app._check_transcription_limits('workspace-test')
        self.assertTrue(execute.called)
        self.assertEqual(app.TRANSCRIPTION_HOURLY_LIMIT, 60)
        self.assertEqual(app.TRANSCRIPTION_CONCURRENCY_LIMIT, 5)

    def test_hourly_limit_returns_actionable_429(self):
        with patch.object(app, 'execute'), patch.object(app, 'query_one', return_value={'count': 60}):
            with self.assertRaises(HTTPException) as caught:
                app._check_transcription_limits('workspace-test')
        self.assertEqual(caught.exception.status_code, 429)
        self.assertIn('60 videos', caught.exception.detail)
        self.assertEqual(caught.exception.headers.get('Retry-After'), '3600')

    def test_concurrency_limit_returns_actionable_429(self):
        with patch.object(app, 'execute'), patch.object(app, 'query_one', side_effect=[{'count': 10}, {'count': 5}]):
            with self.assertRaises(HTTPException) as caught:
                app._check_transcription_limits('workspace-test')
        self.assertEqual(caught.exception.status_code, 429)
        self.assertIn('5/5 active jobs', caught.exception.detail)
        self.assertEqual(caught.exception.headers.get('Retry-After'), '60')

    def test_stale_jobs_are_marked_error_before_counting(self):
        with patch.object(app, 'execute') as execute, patch.object(app, 'query_one', side_effect=[{'count': 0}, {'count': 0}]):
            app._check_transcription_limits('workspace-test')
        sql = execute.call_args.args[0]
        self.assertIn("status='error'", sql)
        self.assertIn("updated_at < NOW()", sql)


if __name__ == '__main__':
    unittest.main()