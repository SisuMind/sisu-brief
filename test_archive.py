import unittest
import tempfile
from core.archive import archive


class Archive(unittest.TestCase):
    def test_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = dict(channel="economy", end_utc="2026-12-28T23:00:00+00:00")
            archive([r], tmp)
            self.assertEqual(archive([r], tmp), {"2026-12-29": {"economy": []}})
            with self.assertRaises(ValueError):
                archive([dict(r, end_utc="2026-12-27T23:00:00+00:00")], tmp)
