#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Map skins in the desktop hub.

Map mods live in %LOCALAPPDATA%\\Parasite\\mods\\maps, the same folder the client's custom mod
panel lists (its Maps tab). The hub shows them with their preview, adds new ones (a file
picked or dropped on the page, or one from Parasite's map catalog) and picks the one the next
game uses. The pick is the saved map choice (mod_historic "map") the injection reads.

The catalog is parasite/maps.json in Parasite's repo, read at runtime: each entry names a .zip,
.fantome or .modpkg by https URL and SHA-256, so only files the catalog vouches for are
installed. Only maps whose authors allow redistribution belong there.
"""

import hashlib
import json
import shutil
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from utils.core.logging import get_logger

log = get_logger()

CATEGORY = "maps"
CATALOG_URL = "https://raw.githubusercontent.com/lustmyself/Parasite/main/parasite/maps.json"
CATALOG_TTL_S = 30 * 60
MAX_MAP_BYTES = 600 * 1024 * 1024
PREVIEW_NAMES = ("preview.png", "preview.jpg", "preview.jpeg", "preview.webp",
                 "META/image.png", "META/image.jpg", "image.png", "image.jpg")
PREVIEW_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}

_state = None  # Parasite's shared state, so a pick made here replaces one made in the client
_lock = threading.Lock()
_catalog: dict = {"at": 0.0, "items": []}
_installing: set = set()


def attach_state(state) -> None:
    global _state
    _state = state


def _storage():
    from injection.mods.storage import ModStorageService
    return ModStorageService()


SUMMONERS_RIFT = 11


def _saved_choice() -> Optional[str]:
    """The saved map mod: Summoner's Rift's (Rose 1.6 saves one per map, "maps"), else the one
    an older Parasite saved for every map ("map")."""
    from utils.core.mod_historic import get_historic_map_mods, get_historic_mod
    picks = get_historic_map_mods()
    value = picks.get(SUMMONERS_RIFT) or next(iter(picks.values()), None) or get_historic_mod("map")
    return value.replace("\\", "/") if isinstance(value, str) and value else None


def _selected() -> Optional[str]:
    """The saved choice, as the id the listing gives the mod: a choice saved under another of
    its names (an older Parasite's folder, "<dir>/<name>") is the mod's identity now."""
    try:
        value = _saved_choice()
    except Exception:  # noqa: BLE001
        return None
    if value:
        try:
            saved = _storage().saved_mod(value)
            if saved is not None:
                return saved.identity
        except Exception:  # noqa: BLE001
            pass
    return value


def _mod_path(storage, entry) -> Path:
    """Where an installed map's mod is: an archive (Rose 1.5.6+ keeps mods as the archive they
    came in), a folder (older Parasites), or nothing once LTK Manager holds it."""
    return storage.mods_root / entry["path"]


def _mod_files(path: Path) -> list:
    """The relative paths of a mod's files, whether it is a folder or an archive."""
    from injection.mods.mod_files import ModFiles
    if not path.exists():
        return []
    with ModFiles(path) as mod:
        return mod.files_under()


def _preview_ref(storage, map_id: str) -> Optional[tuple]:
    """(file, member) of an installed map's preview image: the image Rose keeps beside the
    mod (member None), or one inside the mod (a folder's file, or an archive's member)."""
    from injection.mods.mod_files import ModFiles
    for entry in storage.list_mods_for_category(CATEGORY):
        if entry.get("id") != map_id:
            continue
        saved = storage.saved_mod(entry["id"])
        for candidate in (saved.image_paths() if saved is not None else ()):
            if candidate.is_file() and candidate.suffix.lower() in PREVIEW_TYPES:
                return candidate, None
        path = _mod_path(storage, entry)
        try:
            if path.is_dir():
                for name in PREVIEW_NAMES:
                    candidate = path / name
                    if candidate.is_file() and candidate.suffix.lower() in PREVIEW_TYPES:
                        return candidate, None
            elif path.is_file():
                with ModFiles(path) as mod:
                    for name in PREVIEW_NAMES:
                        if Path(name).suffix.lower() in PREVIEW_TYPES and mod.is_file(name):
                            return path, name
        except Exception as e:  # noqa: BLE001 - a broken mod just has no preview
            log.debug(f"[Maps] No preview for {map_id}: {e}")
        return None
    return None


def _wad_names(paths) -> set:
    """The WAD files (lower case) among a mod's file paths; a WAD may be a file or a folder."""
    names = set()
    for path in paths:
        for part in str(path).replace("\\", "/").lower().split("/"):
            if part.endswith((".wad.client", ".wad")):
                names.add(part)
    return names


def _looks_like_font(paths) -> bool:
    """A font mod: it changes the Bootstrap/UI WADs and no map WAD."""
    wads = _wad_names(paths)
    if not wads or any(name.startswith("map") for name in wads):
        return False
    return any(name.startswith(("bootstrap", "ui.")) for name in wads)


def is_font_mod(path: Path) -> bool:
    """A font mod that ended up among the maps (its archive, or an older Parasite's folder)."""
    try:
        return _looks_like_font(_mod_files(path))
    except Exception:  # noqa: BLE001 - an unreadable mod is not moved
        return False


def _move_to_fonts(storage, entry) -> bool:
    """Hand a font mod found in the maps folder to the Fonts page, then drop it from the maps."""
    path = _mod_path(storage, entry)
    name = entry.get("displayName") or entry["name"]
    work = Path(tempfile.mkdtemp(prefix="parasite-map-font-"))
    try:
        if path.is_dir():
            archive = Path(shutil.make_archive(str(work / entry["name"]), "zip", root_dir=str(path)))
        else:
            # The fonts folder takes it as a .zip, .fantome or .modpkg file of its own
            archive = work / f"{entry['name']}{path.suffix or '.fantome'}"
            shutil.copyfile(path, archive)
        from launcher import parasite_fonts
        parasite_fonts.import_file(archive, display_name=name)
    except Exception as e:  # noqa: BLE001
        log.warning(f"[Maps] Could not move font mod {entry['name']} to Fonts: {e}")
        return False
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if _selected() == entry["id"]:
        select(None)
    storage.delete_category_mod(CATEGORY, entry["id"].split("/", 1)[-1])
    log.info(f"[Maps] {entry['name']} is a font mod: moved it to Fonts")
    return True


def installed() -> list:
    storage = _storage()
    entries = storage.list_mods_for_category(CATEGORY)
    misplaced = [e for e in entries if is_font_mod(_mod_path(storage, e))]
    if misplaced:
        for entry in misplaced:
            _move_to_fonts(storage, entry)
        skip = {e["id"] for e in misplaced}
        entries = [e for e in storage.list_mods_for_category(CATEGORY) if e["id"] not in skip]
    chosen = _selected()
    maps = []
    for entry in entries:
        maps.append({
            "id": entry["id"],
            "name": entry.get("displayName") or entry["name"],
            "description": entry.get("description") or "",
            "preview": _preview_ref(storage, entry["id"]) is not None,
            "selected": entry["id"] == chosen,
        })
    return maps


# ---- catalog ----

def _is_sha256(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value.lower())


def clean_catalog(data) -> list:
    """The catalog's usable entries: https files with a SHA-256, https previews only."""
    items = data.get("maps") if isinstance(data, dict) else None
    result, seen = [], set()
    for item in items or []:
        if not isinstance(item, dict):
            continue
        key, url = item.get("id"), item.get("url")
        if not (isinstance(key, str) and key.replace("-", "").replace("_", "").isalnum() and len(key) <= 64):
            continue
        if not (isinstance(url, str) and url.startswith("https://") and _is_sha256(item.get("sha256"))):
            continue
        if key in seen:
            continue
        seen.add(key)
        preview = item.get("preview")
        result.append({
            "id": key,
            "name": str(item.get("name") or key)[:80],
            "description": str(item.get("description") or "")[:300],
            "author": str(item.get("author") or "")[:80],
            "preview": preview if isinstance(preview, str) and preview.startswith("https://") else "",
            "url": url,
            "sha256": item["sha256"].lower(),
            "file": "map." + (url.rsplit(".", 1)[-1].lower() if url.lower().endswith((".zip", ".fantome", ".modpkg"))
                              else "zip"),
        })
    return result


def catalog(refresh: bool = False) -> list:
    with _lock:
        if not refresh and _catalog["at"] and time.monotonic() - _catalog["at"] < CATALOG_TTL_S:
            return _catalog["items"]
    try:
        import requests
        from config import APP_USER_AGENT
        response = requests.get(CATALOG_URL, timeout=8, headers={"User-Agent": APP_USER_AGENT})
        response.raise_for_status()
        items = clean_catalog(response.json())
    except Exception as e:  # noqa: BLE001
        log.info(f"[Maps] Could not read the map catalog: {e}")
        with _lock:
            items = _catalog["items"]
    with _lock:
        _catalog.update(at=time.monotonic(), items=items)
    return items


def listing() -> dict:
    """What the hub's Map page shows."""
    maps = installed()
    names = {m["name"].casefold() for m in maps}
    from launcher import parasite_default_rift
    built = [parasite_default_rift.catalog_item()]
    items = [dict(item, installed=item["name"].casefold() in names, installing=item["id"] in _installing)
             for item in built + catalog()]
    for item in items:
        item.pop("url", None), item.pop("sha256", None), item.pop("file", None)
    return {"installed": maps, "catalog": items, "selected": _selected()}


# ---- actions ----

def _map_of(map_id: str) -> int:
    """The map a map mod is for (Summoner's Rift when its files don't say)."""
    try:
        storage = _storage()
        saved = storage.saved_mod(map_id)
        on_map = storage.map_of(saved) if saved is not None else None
    except Exception:  # noqa: BLE001
        on_map = None
    return on_map if isinstance(on_map, int) and not isinstance(on_map, bool) else SUMMONERS_RIFT


def _forget_picks(maps) -> None:
    """Drop the injection's current pick of these maps: the next game takes the saved choice
    (the client restores it at champion select)."""
    if _state is None:
        return
    picks = getattr(_state, "selected_map_mods", None)
    if isinstance(picks, dict):
        kept = {k: v for k, v in picks.items() if k not in maps}
        if kept != picks:
            _state.selected_map_mods = kept
    else:  # a state that holds one map mod only
        _state.selected_map_mod = None


def select(map_id: Optional[str]) -> str:
    """The map the next game uses (None: League's own). Saved as Rose 1.6 does, one per map:
    a choice saved only under the old "map" key was dropped by the next game's injection, and
    the hub went back to League's own."""
    from utils.core.mod_historic import (clear_historic_map_mod, clear_historic_mod, get_historic_map_mods,
                                         write_historic_map_mod)
    if not map_id:
        maps = set(get_historic_map_mods()) | {SUMMONERS_RIFT}
        for on_map in maps:
            clear_historic_map_mod(on_map)
        clear_historic_mod("map")
        _forget_picks(maps)
        return "Harita: League'in kendi haritası"
    entry = next((m for m in installed() if m["id"] == map_id), None)
    if entry is None:
        return "Bu harita artık yok"
    on_map = _map_of(map_id)
    write_historic_map_mod(on_map, map_id)
    clear_historic_mod("map")
    _forget_picks({on_map})
    log.info(f"[Maps] Map skin for the next game: {map_id} (map {on_map})")
    return f"Sonraki maçta harita: {entry['name']}"


def delete(map_id: str) -> str:
    entry = next((m for m in installed() if m["id"] == map_id), None)
    if entry is None:
        return ""
    if entry["selected"]:
        select(None)
    name = map_id.split("/", 1)[-1]
    return f"{entry['name']} silindi" if _storage().delete_category_mod(CATEGORY, name) else "Silinemedi"


def import_file(path: Path, display_name: Optional[str] = None) -> str:
    """Add a map mod archive (.zip, .fantome, .modpkg) to the maps folder."""
    storage = _storage()
    added = storage.import_category_mod_file(CATEGORY, path)
    mod_name = added.name
    if display_name:
        try:
            storage.set_category_mod_display_name(CATEGORY, mod_name, display_name)
        except Exception as e:  # noqa: BLE001
            log.debug(f"[Maps] Could not name {mod_name}: {e}")
    log.info(f"[Maps] Added map mod {mod_name}")
    _place(added.identity_path)
    return mod_name


def _place(path) -> None:
    """Fit the mod to the game's files now, so its first game applies it (Rose 1.6+)."""
    try:
        from launcher import parasite_placement
        parasite_placement.prepare([path])
    except Exception as e:  # noqa: BLE001 - placed by the background check later
        log.debug(f"[Maps] Could not queue the placement of {path}: {e}")


def _archive_is_font(path: Path) -> bool:
    """A dropped archive that is a font mod (it goes to the Fonts page instead)."""
    try:
        return _looks_like_font(_mod_files(path))
    except Exception:  # noqa: BLE001
        return False


def import_upload(name: str, stream, length: int) -> str:
    """A file dropped on the hub page, streamed in from the hub server."""
    suffix = Path(name or "").suffix.lower()
    if suffix not in (".zip", ".fantome", ".modpkg"):
        return "Yalnızca .zip, .fantome ve .modpkg dosyaları eklenebilir"
    if not 0 < length <= MAX_MAP_BYTES:
        return "Dosya çok büyük"
    work = Path(tempfile.mkdtemp(prefix="parasite-map-"))
    try:
        target = work / (Path(name).stem.strip()[:80] + suffix)
        left = length
        with target.open("wb") as handle:
            while left > 0:
                chunk = stream.read(min(left, 1024 * 1024))
                if not chunk:
                    return "Dosya yarım geldi"
                handle.write(chunk)
                left -= len(chunk)
        if _archive_is_font(target):
            from launcher import parasite_fonts
            mod_name = parasite_fonts.import_file(target)
            return f"{mod_name} bir font modu: Fontlar sekmesine eklendi"
        mod_name = import_file(target)
        return f"{mod_name} eklendi"
    except (OSError, ValueError) as e:
        log.warning(f"[Maps] Could not add {name}: {e}")
        return f"Eklenemedi: {e}"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _build_default_rift() -> str:
    """The default Summoner's Rift, built from the player's game (parasite_default_rift)."""
    from launcher import parasite_default_rift
    key = parasite_default_rift.CATALOG_ID
    with _lock:
        if key in _installing:
            return ""
        _installing.add(key)
    try:
        return parasite_default_rift.install()
    finally:
        with _lock:
            _installing.discard(key)


def install(catalog_id: str) -> str:
    """Download a catalog map, check its SHA-256 and add it."""
    if catalog_id == "default-rift":
        return _build_default_rift()
    item = next((i for i in catalog() if i["id"] == catalog_id), None)
    if item is None:
        return "Bu harita katalogda yok"
    with _lock:
        if catalog_id in _installing:
            return ""
        _installing.add(catalog_id)
    work = Path(tempfile.mkdtemp(prefix="parasite-map-"))
    try:
        import requests
        from config import APP_USER_AGENT
        target = work / item["file"].replace("map", catalog_id, 1)
        digest = hashlib.sha256()
        size = 0
        with requests.get(item["url"], stream=True, timeout=30, headers={"User-Agent": APP_USER_AGENT}) as response:
            response.raise_for_status()
            with target.open("wb") as handle:
                for chunk in response.iter_content(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_MAP_BYTES:
                        return "Dosya çok büyük"
                    digest.update(chunk)
                    handle.write(chunk)
        if digest.hexdigest() != item["sha256"]:
            log.warning(f"[Maps] {catalog_id}: SHA-256 does not match the catalog; not installed")
            return "İndirilen dosya katalogla eşleşmiyor; kurulmadı"
        import_file(target, display_name=item["name"])
        return f"{item['name']} kuruldu"
    except Exception as e:  # noqa: BLE001
        log.warning(f"[Maps] Could not install {catalog_id}: {e}")
        return "Harita indirilemedi"
    finally:
        with _lock:
            _installing.discard(catalog_id)
        shutil.rmtree(work, ignore_errors=True)


def preview_bytes(map_id: str) -> Optional[tuple]:
    """(bytes, content type) of an installed map's preview."""
    ref = _preview_ref(_storage(), map_id)
    if ref is None:
        return None
    path, member = ref
    try:
        if member is None:
            return path.read_bytes(), PREVIEW_TYPES[path.suffix.lower()]
        from injection.mods.mod_files import ModFiles
        with ModFiles(path) as mod:
            return mod.read(member), PREVIEW_TYPES[Path(member).suffix.lower()]
    except Exception:  # noqa: BLE001
        return None


def open_folder() -> str:
    import os
    import sys
    folder = _storage().mods_root / CATEGORY
    if sys.platform == "win32":
        os.startfile(folder)
    return ""


def dumps_listing() -> bytes:
    return json.dumps(listing(), ensure_ascii=False).encode("utf-8")
