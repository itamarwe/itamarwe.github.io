"""Regression checks for later flights and interrupted evidence extraction."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from review_illumination import extract_frame, sample_times


class IlluminationReviewTests(unittest.TestCase):
    def test_later_sortie_is_included(self):
        video = {
            'slug': 'example',
            'segments': [
                {'type': 'banner_start', 'time': 0},
                {'type': 'flight_start', 'time': 8},
                {'type': 'pause_start', 'time': 12},
                {'type': 'new_flight_start', 'time': 20},
                {'type': 'pause_start', 'time': 30},
                {'type': 'new_flight_start', 'time': 40},
                {'type': 'replay_start', 'time': 50},
            ],
        }
        self.assertEqual(sample_times(video), [10, 22, 42])

    def test_timeout_removes_partial_frame_and_retry_succeeds(self):
        def timeout(command, **kwargs):
            Path(command[-1]).write_bytes(b'partial JPEG')
            raise subprocess.TimeoutExpired(command, 60)

        def succeed(command, **kwargs):
            Image.new('RGB', (320, 180), 'black').save(command[-1])
            return subprocess.CompletedProcess(command, 0, stderr='')

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'frame.jpg'
            with patch('review_illumination.subprocess.run', side_effect=timeout):
                with self.assertRaises(subprocess.TimeoutExpired):
                    extract_frame({'slug': 'example'}, 10, target, 'source.mp4')
            self.assertEqual(list(Path(directory).iterdir()), [])
            with patch('review_illumination.subprocess.run', side_effect=succeed):
                extract_frame({'slug': 'example'}, 10, target, 'source.mp4')
            with Image.open(target) as frame:
                frame.load()
                self.assertEqual(frame.size, (320, 180))

    def test_invalid_cached_frame_is_replaced(self):
        def succeed(command, **kwargs):
            Image.new('RGB', (320, 180), 'black').save(command[-1])
            return subprocess.CompletedProcess(command, 0, stderr='')

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'frame.jpg'
            target.write_bytes(b'partial JPEG from an older run')
            with patch('review_illumination.subprocess.run', side_effect=succeed):
                extract_frame({'slug': 'example'}, 10, target, 'source.mp4')
            with Image.open(target) as frame:
                frame.load()
                self.assertEqual(frame.size, (320, 180))


if __name__ == '__main__':
    unittest.main()
