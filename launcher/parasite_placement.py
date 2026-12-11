#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mods Parasite adds itself are placed in the game's files ahead of time.

Since Rose 1.6 a mod is applied by writing it into the game's WADs, and it has to be
"placed" (fitted to this game version's files) before a game: a mod that has no placement
for this game version is left out of the game ("needs a refresh"). Rose places a mod when
it is added through its own menus, and players refresh the rest in its settings.

The mods the Parasite hub adds (maps, fonts, the default Rift) and the custom skins of the
hub's Custom skins tab don't go through those menus, so this module places them: right after
they are added or switched on, and in the background after a game or Parasite update, while
no champion select or game is on.
"""

import threading
import time
from pathlib import Path
from typing import Iterable, List, Optional

from utils.core.logging import get_logger

log = get_logger()

CHECK_EVERY_S = 5 * 60
BUSY_PHASES = ("ChampSelect", "GameStart", "InProgress", "Reconnect")

_manager = None  # Rose's InjectionManager
_state = None
_handler = None  # the client plugins' MessageHandler: selects saved mods again once placed
_lock = threading.Lock()  # one placement at a time
_queue: List[Path] = []
_queue_lock = threading.Lock()
_wake = threading.Event()
_started = False


def attach(injection_manager, state) -> None:
    """Start placing in the background (main/core/initialization.py)."""
    global _manager, _state, _started
    _manager, _state = injection_manager, state
    if _started:
        return
    _started = True
    threading.Thread(target=_run, daemon=True, name="ParasitePlacement").start()


def attach_handler(handler) -> None:
    """pengu/core/skin_monitor.py: the saved map, font... picked before they were placed were
    refused at startup ("needs a refresh"); once placed, they are selected again through it."""
    global _handler
    _handler = handler


def _restore_selection() -> None:
    handler = _handler
    if handler is None:
        return
    try:
        handler._restore_saved_selection()
        log.info("[Placement] Saved mod selection restored")
    except Exception as e:  # noqa: BLE001 - the client's mod wheel restores it when opened
        log.debug(f"[Placement] Could not restore the saved selection: {e}")


def _backend():
    manager = _manager
    if manager is None:
        return None
    try:
        manager._ensure_initialized()  # lazy in Rose: made at the first injection otherwise
    except Exception as e:  # noqa: BLE001
        log.debug(f"[Placement] Injection not ready: {e}")
        return None
    injector = getattr(manager, "injector", None)
    return getattr(injector, "backend", None)


def _busy() -> bool:
    return getattr(_state, "phase", None) in BUSY_PHASES


def prepare(paths: Iterable[Path]) -> None:
    """Place these mods soon (in the background): one just added or switched on."""
    added = False
    with _queue_lock:
        for path in paths:
            path = Path(path)
            if path not in _queue:
                _queue.append(path)
                added = True
    if added:
        _wake.set()


def _wanted() -> List[Path]:
    """The mods Parasite's own features would put in a game: the custom skins switched on in
    the hub, and the map, font and other mods selected for every game."""
    paths: List[Path] = []
    try:
        from pengu.communication.parasite_custom_skins import enabled_paths
        paths += enabled_paths()
    except Exception as e:  # noqa: BLE001
        log.debug(f"[Placement] Could not list the custom skins: {e}")
    try:
        from injection.core.manager import selected_mod_paths
        paths += selected_mod_paths(_state)
    except Exception as e:  # noqa: BLE001
        log.debug(f"[Placement] Could not list the selected mods: {e}")
    # The map and font picked in the hub: saved choices, read by the injection at the game
    try:
        from injection.mods.storage import ModStorageService
        from utils.core.mod_historic import get_historic_map_mods, get_historic_mod
        storage = ModStorageService()
        for value in [*get_historic_map_mods().values(), get_historic_mod("map"), get_historic_mod("font")]:
            saved = storage.saved_mod(value.replace("\\", "/")) if isinstance(value, str) and value else None
            path = saved.parasite_copy if saved is not None else None
            if path is not None and path not in paths:
                paths.append(path)
    except Exception as e:  # noqa: BLE001
        log.debug(f"[Placement] Could not list the saved map and font: {e}")
    return paths


def place(path: Path) -> Optional[bool]:
    """Place one mod now when it needs it. True: placed (or already was), False: it cannot be
    applied to this game version, None: not now (busy, no game folder): tried again later.
    A mod placed by this call is added to _placed_now."""
    backend = _backend()
    if backend is None or _busy():
        return None
    path = Path(path)
    with _lock:
        try:
            if not path.is_file():
                return False
            if backend.needs_refresh(path) is not True:
                return True
            started = time.monotonic()
            result = backend.place_now(path)
        except Exception as e:  # noqa: BLE001 - tried again at the next check
            log.warning(f"[Placement] Could not place {path.name}: {e}")
            return None
        if result is None:
            return None
        if not result.placed:
            log.warning(f"[Placement] {path.name} cannot be applied to this game version")
            return False
        log.info(f"[Placement] Placed {path.name} in {time.monotonic() - started:.1f}s"
                 + (f", left out: {len(result.left_out)}" if result.left_out else ""))
        _placed_now.append(path)
        return True


_placed_now: List[Path] = []


def _run() -> None:
    time.sleep(20)  # let startup finish first
    while _busy():  # rebuilding reads the map's WAD: not while it is being written
        time.sleep(30)
    try:
        from launcher import parasite_default_rift
        parasite_default_rift.rebuild_if_outdated()
    except Exception as e:  # noqa: BLE001
        log.warning(f"[Placement] Default Rift check failed: {e}")
    last_check = 0.0
    while True:
        _wake.wait(timeout=30)
        _wake.clear()
        with _queue_lock:
            todo, _queue[:] = list(_queue), []
        if time.monotonic() - last_check >= CHECK_EVERY_S:
            last_check = time.monotonic()
            todo += [p for p in _wanted() if p not in todo]
        later = []
        _placed_now.clear()
        for path in todo:
            if place(path) is None:
                later.append(path)
        if _placed_now:
            _restore_selection()
        if later:
            with _queue_lock:
                _queue.extend(p for p in later if p not in _queue)
