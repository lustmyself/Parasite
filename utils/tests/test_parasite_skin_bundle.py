import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from utils.download import parasite_skin_bundle, skin_sync
from utils.download.repo_downloader import RepoDownloader
from utils.download.skin_sync import SkinSync
from utils.tests.test_skin_sync import FakeGitHub, FakeResponse

FILES = {
    "skins/1/1001/1001.fantome": b"skin 1001",
    "skins/1/1001/1001.png": b"preview",
    "skins/1/1001/1002/1002.fantome": b"chroma 1002",
    "classic/1/1001/1001.fantome": b"classic 1001",
    "resources/en/skin_ids.json": b"{}",
}


def archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as bundle:
        for path, data in files.items():
            bundle.writestr(path, data)
    return buffer.getvalue()


class FakeRelease(FakeGitHub):
    """FakeGitHub plus the skins-library release asset (with Range support)."""

    def __init__(self, files, bundle=None):
        super().__init__(files)
        self.bundle = bundle
        self.cut_at = None  # stop the archive after this many bytes once

    def get(self, url, headers=None, stream=False, timeout=None):
        if url != parasite_skin_bundle.BUNDLE_URL:
            return super().get(url, headers=headers, stream=stream, timeout=timeout)
        self.calls.append(url)
        if self.bundle is None:
            return FakeResponse(404)
        start = 0
        ranged = (headers or {}).get("Range")
        if ranged:
            start = int(ranged.split("=")[1].rstrip("-"))
            if start >= len(self.bundle):
                return FakeResponse(416)
        body = self.bundle[start:]
        length = len(body)
        if self.cut_at is not None:
            body, self.cut_at = body[:self.cut_at], None
        return FakeResponse(206 if ranged else 200, body, {"Content-Length": str(length)})


class SkinBundleTests(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.skins = self.root / "skins"
        self.skins.mkdir()
        self.downloader = RepoDownloader(target_dir=self.skins)
        for target, value in ((parasite_skin_bundle, ("MIN_FILES", 3)), (skin_sync.time, ("sleep", None))):
            name, new = value
            patcher = patch.object(target, name, new) if new is not None else patch.object(target, name)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_sync(self, github):
        with patch.object(SkinSync, "_session", lambda sync: github):
            return SkinSync(
                self.downloader._resolve_local_path,
                [self.skins, self.downloader.classic_dir, self.downloader.resources_dir],
                self.skins,
                workers=2,
            ).run()

    def file_downloads(self, github):
        return [url for url in github.downloads() if url != parasite_skin_bundle.BUNDLE_URL]

    def test_a_first_start_takes_the_archive_instead_of_each_file(self):
        github = FakeRelease(FILES, archive(FILES))
        result = self.run_sync(github)

        self.assertTrue(result.complete)
        self.assertEqual(result.downloaded, 5)
        self.assertEqual(self.file_downloads(github), [])
        for path, data in FILES.items():
            self.assertEqual(self.downloader._resolve_local_path(path).read_bytes(), data)
        self.assertFalse((self.root / parasite_skin_bundle.BUNDLE_DIR).exists())
        # recorded: the next start downloads nothing
        github.calls.clear()
        self.assertTrue(self.run_sync(github).complete)
        self.assertEqual(github.downloads(), [])

    def test_files_the_archive_lacks_or_holds_older_come_one_by_one(self):
        old = dict(FILES)
        old["skins/1/1001/1001.png"] = b"older preview"
        del old["resources/en/skin_ids.json"]
        github = FakeRelease(FILES, archive(old))
        result = self.run_sync(github)

        self.assertTrue(result.complete)
        self.assertEqual(sorted(u.rsplit("/", 1)[1] for u in self.file_downloads(github)),
                         ["1001.png", "skin_ids.json"])
        self.assertEqual(self.downloader._resolve_local_path("skins/1/1001/1001.png").read_bytes(), b"preview")

    def test_no_archive_means_the_usual_download(self):
        github = FakeRelease(FILES, None)
        result = self.run_sync(github)

        self.assertTrue(result.complete)
        self.assertEqual(len(self.file_downloads(github)), 5)

    def test_a_small_download_does_not_use_the_archive(self):
        github = FakeRelease(FILES, archive(FILES))
        self.run_sync(github)
        (self.downloader._resolve_local_path("skins/1/1001/1001.png")).unlink()
        github.calls.clear()
        self.run_sync(github)

        self.assertNotIn(parasite_skin_bundle.BUNDLE_URL, github.calls)

    def test_an_interrupted_archive_resumes_on_the_next_start(self):
        bundle = archive(FILES)
        github = FakeRelease(FILES, bundle)
        github.cut_at = len(bundle) // 2
        with patch.object(skin_sync.SkinSync, "download",
                          lambda self, manifest, state, todo: skin_sync.SyncResult(complete=False, pending=[e[0] for e in todo])):
            self.run_sync(github)
        part = self.root / parasite_skin_bundle.BUNDLE_DIR / parasite_skin_bundle.BUNDLE_PART
        self.assertEqual(part.stat().st_size, len(bundle) // 2)

        github.calls.clear()
        result = self.run_sync(github)
        self.assertTrue(result.complete)
        self.assertEqual(self.file_downloads(github), [])
        self.assertFalse(part.exists())

    def test_a_broken_archive_is_dropped(self):
        github = FakeRelease(FILES, b"not a zip at all")
        result = self.run_sync(github)

        self.assertTrue(result.complete)
        self.assertEqual(len(self.file_downloads(github)), 5)
        self.assertFalse((self.root / parasite_skin_bundle.BUNDLE_DIR / parasite_skin_bundle.BUNDLE_PART).exists())


if __name__ == "__main__":
    unittest.main()
