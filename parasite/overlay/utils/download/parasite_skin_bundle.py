"""The skin library in one archive, for a first start.

The library is ~11000 small files. Fetched one by one from raw.githubusercontent.com
the time goes into the requests, not the bytes: on a connection far from GitHub's
servers a first start took a quarter of an hour (~0.2 MB/s) while the line had far more
to give. A large download (a new PC, a library wiped) therefore first takes
skins-library.zip, one file, from the "skins-library" release (built by
.github/workflows/skins-mirror.yml from the "skins" branch), and unpacks the files the
manifest still lists with the same blob SHA. Whatever the archive lacks or holds in an
older version is left for SkinSync's usual per-file download, so an archive behind the
manifest only makes less of the download fast. A failed or interrupted archive download
changes nothing: the part already downloaded is resumed on the next start.
"""

from __future__ import annotations

import hashlib
import os
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

from utils.core.atomic_file import atomic_write
from utils.core.logging import get_logger

log = get_logger()

BUNDLE_URL = "https://github.com/lustmyself/Parasite/releases/download/skins-library/skins-library.zip"
BUNDLE_DIR = ".skin_bundle"
BUNDLE_PART = "skins-library.zip.part"
# Below this the per-file download is quick enough
MIN_FILES = 400
MIN_BYTES = 24 * 1024 * 1024
UNPACK_WORKERS = 4
CHUNK = 1024 * 1024
TIMEOUT_S = 60

Entry = Tuple[str, Path, str, int]


def _size(num: float) -> str:
    return f"{num / (1024 * 1024):.1f} MB"


def worth_it(todo: List[Entry]) -> bool:
    return len(todo) >= MIN_FILES or sum(entry[3] for entry in todo) >= MIN_BYTES


def bundle_dir(sync) -> Path:
    # Next to the library's folders, not in them: the sync scans those
    return Path(sync.state_path).parent.parent / BUNDLE_DIR


def download(sync, part: Path) -> bool:
    """skins-library.zip into *part*, resuming what is there; True once it is whole."""
    part.parent.mkdir(parents=True, exist_ok=True)
    have = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={have}-"} if have else {}
    with sync._session().get(BUNDLE_URL, headers=headers, stream=True, timeout=TIMEOUT_S) as response:
        if response.status_code == 416:  # nothing left to send: the part is whole
            return True
        if response.status_code == 404:
            log.info("[SKINS] No skin library archive published; downloading file by file")
            return False
        response.raise_for_status()
        if response.status_code != 206:
            have = 0  # the server sent it all again
        total = have + int(response.headers.get("Content-Length") or 0)
        done = have
        started, last = time.monotonic(), 0.0
        with open(part, "ab" if have else "wb") as handle:
            for chunk in response.iter_content(chunk_size=CHUNK):
                if not chunk:
                    continue
                handle.write(chunk)
                done += len(chunk)
                now = time.monotonic()
                if now - last >= 0.25 and total:
                    last = now
                    speed = (done - have) / max(now - started, 0.001)
                    sync._emit(15 + 60 * done / total,
                               f"Skin kütüphanesi indiriliyor... {_size(done)} / {_size(total)} "
                               f"({_size(speed)}/sn)")
        if total and done != total:
            log.warning(f"[SKINS] The skin library archive stopped at {done} of {total} bytes")
            return False
    log.info(f"[SKINS] Skin library archive downloaded ({_size(done)})")
    return True


def _unpack(archive: Path, entries: List[Entry]) -> List[Tuple[str, Optional[os.stat_result], str]]:
    """(path, stat, sha) of each entry placed from the archive; stat None when it was not."""
    placed = []
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        for path, local, sha, size in entries:
            if path not in names:
                placed.append((path, None, sha))
                continue
            try:
                info = bundle.getinfo(path)
                if info.file_size != size:
                    placed.append((path, None, sha))
                    continue
                digest = hashlib.sha1(b"blob %d\0" % size)
                with bundle.open(info) as source, atomic_write(local, "wb", durable=False) as handle:
                    for chunk in iter(lambda: source.read(CHUNK), b""):
                        handle.write(chunk)
                        digest.update(chunk)
                    if digest.hexdigest() != sha:
                        raise ValueError("another version of the file")
                placed.append((path, local.stat(), sha))
            except (OSError, ValueError, zipfile.BadZipFile) as e:
                log.debug(f"[SKINS] Not taken from the archive: {path}: {e}")
                placed.append((path, None, sha))
    return placed


def prefetch(sync, manifest, state: dict, todo: List[Entry]) -> Tuple[List[Entry], int]:
    """What is left to download after the archive, and how many files it gave."""
    if not worth_it(todo):
        return todo, 0
    folder = bundle_dir(sync)
    part = folder / BUNDLE_PART
    try:
        log.info(f"[SKINS] {len(todo)} files to download: taking the skin library archive first")
        sync._emit(15, "Skin kütüphanesi tek paket olarak indiriliyor...", force=True)
        if not download(sync, part):
            return todo, 0
        sync._emit(75, "Skin kütüphanesi açılıyor...", force=True)
        groups = [todo[i::UNPACK_WORKERS] for i in range(UNPACK_WORKERS)]
        with ThreadPoolExecutor(max_workers=UNPACK_WORKERS, thread_name_prefix="SkinBundle") as pool:
            results = [row for rows in pool.map(lambda group: _unpack(part, group), groups) for row in rows]
    except (requests.RequestException, OSError, zipfile.BadZipFile) as e:
        log.warning(f"[SKINS] The skin library archive could not be used ({e}); downloading file by file")
        if isinstance(e, zipfile.BadZipFile):
            _remove(part)
        return todo, 0
    known: Dict[str, list] = state["files"]
    placed = set()
    for path, stat, sha in results:
        if stat is not None:
            known[path] = [sha, stat.st_size, stat.st_mtime_ns]
            placed.add(path)
    sync._save_state(state)
    _remove(part)
    left = [entry for entry in todo if entry[0] not in placed]
    log.info(f"[SKINS] {len(placed)} files from the archive, {len(left)} left to download")
    return left, len(placed)


def _remove(part: Path) -> None:
    try:
        part.unlink()
        part.parent.rmdir()
    except OSError:
        pass
