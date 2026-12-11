import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from launcher.update import update_sequence
from launcher.update.update_sequence import UpdateSequence

class PrepareUpdateTests(unittest.TestCase):
    """Preparing an update downloads the update package and nothing else:
    the game hashes file Parasite used to fetch beside it is gone."""

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.install_dir = Path(temp_dir.name) / "Parasite"
        self.install_dir.mkdir()
        self.extracted = Path(temp_dir.name) / "staging"
        self.sequence = UpdateSequence.__new__(UpdateSequence)
        self.sequence.github_client = Mock()
        self.sequence.downloader = Mock()
        self.sequence.downloader.download_update.side_effect = (
            lambda url, path, *rest: path.write_bytes(b"package") or True)
        self.sequence.installer = Mock()
        self.sequence.installer.workspace.return_value = Path(temp_dir.name) / "Parasite.update"
        self.sequence.installer.workspace.return_value.mkdir()
        background = patch("launcher.parasite_autoupdate.predownloaded", return_value=None)
        background.start()
        self.addCleanup(background.stop)
        self.sequence.installer.extract_update.return_value = self.extracted
        self.sequence.installer.install.return_value = True

    def prepare(self):
        with patch.object(update_sequence.sys, "executable", str(self.install_dir / "Parasite.exe")):
            return self.sequence._prepare_update(
                {}, "9.9.9", {"browser_download_url": "https://example.invalid/u",
                              "sha256": hashlib.sha256(b"package").hexdigest()}, Mock(), Mock(), None,
            )

    def test_only_the_update_package_is_downloaded(self):
        self.assertTrue(self.prepare())

        self.assertEqual([call[0] for call in self.sequence.downloader.method_calls], ["download_update"])
        self.sequence.installer.install.assert_called_once()

if __name__ == "__main__":
    unittest.main()
