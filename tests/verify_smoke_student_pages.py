"""Offline regression checks for the public Pages smoke probe."""
from pathlib import Path
import sys
from unittest import TestCase, main
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import smoke_student_pages as smoke


class Smoke(TestCase):
    def test_only_direct_404_proves_exclusion(self):
        path = 'tests/verify.py'
        url = smoke.BASE + path + '?pages-smoke=key'
        for status, final_url, expected in (
            (404, url, None), (503, url, 'HTTP 503'),
            (403, url, 'HTTP 403'), (404, url + '-redirect', 'HTTP 404'),
        ):
            with self.subTest(status=status, final_url=final_url):
                with patch.object(smoke, 'urlopen', side_effect=HTTPError(final_url, status, '', {}, None)):
                    self.assertEqual(smoke.compare(path, None, 'key'), expected)
        response = MagicMock()
        response.__enter__.return_value = response
        response.geturl.return_value = url
        response.status = 200
        with patch.object(smoke, 'urlopen', return_value=response):
            self.assertEqual(smoke.compare(path, None, 'key'), 'expected 404, received 200')

    def test_recovery_on_fourth_attempt(self):
        self.check_retry(['HTTP 503'] * 3 + [None], 0, [5, 10, 20])

    def test_persistent_unavailability_fails(self):
        self.check_retry(['HTTP 503'] * 5, 1, [5, 10, 20, 20])

    def test_persistent_exposure_fails(self):
        self.check_retry(['expected 404, received 200'] * 5, 1, [5, 10, 20, 20])

    def check_retry(self, outcomes, expected, delays):
        with patch.object(smoke, 'EXCLUDED', ('tests/verify.py',)), \
             patch.object(smoke, 'read_manifest', return_value=[]), \
             patch.object(smoke, 'sleep') as sleep, \
             patch.object(smoke, 'compare', side_effect=lambda path, file, key: next(results) if file is None else None) as compare:
            results = iter(outcomes)
            self.assertEqual(smoke.main(), expected)
            self.assertEqual([call.args[0] for call in sleep.call_args_list], delays)
            self.assertEqual(sum(call.args[1] is not None for call in compare.call_args_list), 1)


if __name__ == '__main__':
    main()
