#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Main entry point for Parasite
"""

import argparse
import sys
from typing import Optional
from pathlib import Path

# Python version check
MIN_PYTHON = (3, 11)
if sys.version_info < MIN_PYTHON:
    raise RuntimeError(
        f"Parasite requires Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer. "
        "Please upgrade your interpreter and rebuild the application."
    )


# Setup console first (before any imports that might use it)
from .setup.console import setup_console, redirect_none_streams, start_console_buffer_manager
setup_console()
redirect_none_streams()
start_console_buffer_manager()

# Setup signal handlers
from .core.signals import setup_signal_handlers
setup_signal_handlers()

# Now import everything else
from .setup.arguments import setup_arguments
from .setup.initialization import convert_stored_mods, setup_logging_and_cleanup, initialize_tray_manager
from .core.lockfile import check_single_instance
from .core.initialization import initialize_core_components
from .core.threads import initialize_threads
from .core.lcu_handler import create_lcu_disconnection_handler
from .core.cleanup import perform_cleanup
from .runtime.loop import run_main_loop

import utils.integration.pengu_loader as pengu_loader
from state import AppStatus
from utils.core.logging import get_logger, log_success
from utils.core.issue_reporter import report_issue
from utils.threading.thread_manager import ThreadManager, create_daemon_thread
from config import APP_VERSION, MAIN_LOOP_FORCE_QUIT_TIMEOUT_S, get_config_option, set_config_option
from injection.config.config_manager import ConfigManager
from injection.game.game_detector import GameDetector
from injection.mods.mod_facts import remove_unpacked_leftovers
import time

log = get_logger()


def _warn_pengu_activation_failed() -> None:
    """Tell the user Parasite will not show in the client because Pengu Loader is not active.

    Parasite's own Troubleshooting panel lives in the client plugins, the part that
    failed, so this has to be a Windows dialog. It runs on its own thread so
    startup goes on while it is open.
    """
    log = get_logger()
    log.error("[Pengu] Activation failed - Parasite will not appear in the League client")
    report_issue(
        "PENGU_ACTIVATION_FAILED",
        "error",
        "Pengu Loader could not be activated, so Parasite did not appear in the League client.",
        hint="Close the League client, then restart Parasite. If it happens again, make sure your antivirus is not blocking Pengu Loader.",
    )
    if sys.platform != "win32":
        return

    def show():
        import ctypes
        try:
            ctypes.windll.user32.MessageBoxW(
                0,
                "Parasite, Pengu Loader'ı etkinleştiremedi; bu yüzden League istemcisinde görünmeyecek.\n\n"
                "League istemcisini kapat, sonra Parasite'ı yeniden başlat.\n"
                "Yine olursa antivirüsünün Pengu Loader'ı engellemediğinden emin ol.\n\n"
                "Ayrıntılar %LOCALAPPDATA%\\Parasite\\logs\\ klasöründe.",
                "Parasite - Pengu Loader",
                0x50030,  # MB_OK | MB_ICONWARNING | MB_SETFOREGROUND | MB_TOPMOST
            )
        except Exception as e:
            log.warning(f"[Pengu] Could not show the activation warning: {e}")

    create_daemon_thread(show, "PenguActivationWarning").start()


def _warn_pengu_injection_failed(client_pid: int) -> None:
    """Pengu Loader was activated, but the client checked once the LCU was up
    has no Pengu module and Parasite's plugin never reached the bridge
    (utils.integration.startup_verifier). Called on the verifier's thread."""
    log = get_logger()
    report_issue(
        "PENGU_INJECTION_FAILED",
        "error",
        "Pengu Loader was not loaded into the League client, so Parasite did not appear in it.",
        details={"client_pid": client_pid},
        hint="Right-click Parasite in the system tray and choose Diagnose Parasite startup.",
    )
    if sys.platform != "win32":
        return

    import ctypes
    try:
        ctypes.windll.user32.MessageBoxW(
            0,
            "Parasite bu League istemcisine yüklenmedi: Pengu Loader'ın DLL'i istemcide yok.\n\n"
            "Sistem tepsisindeki Parasite simgesine sağ tıkla ve Başlangıç sorununu tanıla'yı seç. "
            "Rapor toplanırken League açık kalsın.\n\n"
            "Sonra nedenini bulabilmemiz için report.txt ve report.json dosyalarını bir GitHub sorun bildirimine ekle (https://github.com/lustmyself/Parasite/issues). "
            "İlk bakış için onları bir yapay zekâ asistanına da yapıştırabilirsin.",
            "Parasite - İstemciye yüklenemedi",
            0x50030,  # MB_OK | MB_ICONWARNING | MB_SETFOREGROUND | MB_TOPMOST
        )
    except Exception as e:
        log.warning(f"[Pengu] Could not show the injection warning: {e}")


def _setup_pengu_and_injection(lcu, injection_manager, activate_pengu: bool = True) -> None:
    """
    Detect and save leaguepath/clientpath, then setup Pengu Loader and injection system.

    Args:
        activate_pengu: If True, activate Pengu Loader (startup couldn't).
                        If False, skip Pengu activation (done at startup, or a
                        reconnection after account swap).
    """
    log.info("Detecting League paths...")

    # Detect paths using GameDetector (only once)
    config_manager = ConfigManager()
    game_detector = GameDetector(config_manager)
    league_path, client_path = game_detector.detect_paths()

    if not league_path or not client_path:
        log.warning("Could not detect League paths, skipping setup")
        return

    # Save paths to cf.ini
    log.info("Saving League paths to cf.ini: league=%s, client=%s", league_path, client_path)
    config_manager.save_paths(str(league_path), str(client_path))

    # Verify paths are written to cf.ini (with retries)
    max_verify_attempts = 5
    verify_interval = 0.2
    paths_verified = False

    for attempt in range(max_verify_attempts):
        saved_league_path = config_manager.load_league_path()
        saved_client_path = config_manager.load_client_path()

        if saved_league_path and saved_client_path:
            # Normalize paths for comparison
            saved_league_normalized = str(Path(saved_league_path).resolve())
            saved_client_normalized = str(Path(saved_client_path).resolve())
            league_normalized = str(league_path.resolve())
            client_normalized = str(client_path.resolve())

            if saved_league_normalized == league_normalized and saved_client_normalized == client_normalized:
                paths_verified = True
                log.info("Paths verified in cf.ini")
                break

        if attempt < max_verify_attempts - 1:
            time.sleep(verify_interval)

    if not paths_verified:
        log.warning("Could not verify paths in cf.ini, continuing anyway")

    # Set client path in Pengu Loader and activate (skip on reconnection)
    if activate_pengu:
        log.info("Setting client path in Pengu Loader and activating...")
        if not pengu_loader.activate_on_start(str(client_path)):
            _warn_pengu_activation_failed()

    # Initialize injection system now (with detected paths already in cf.ini)
    log.info("Initializing injection system...")
    injection_manager.initialize_when_ready()


def _update_registry_version() -> None:
    """Update the DisplayVersion in Windows registry to match the current app version.

    After an auto-update the Inno Setup registry entry still shows the version
    that was originally installed.  Writing the current ``APP_VERSION`` on every
    startup keeps "Apps & features" in sync.

    Inno names its entry after the AppId (``AppId={{...}}`` keeps the closing
    ``}}``). Older installers also wrote ``Uninstall\\Parasite``, which stays until
    a newer installer runs, so that one is kept in sync too while it exists.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    try:
        import winreg
    except ImportError:
        return
    uninstall = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for name in ("{D0EF746D-DCEE-4F08-BD14-FB226CB630F3}}_is1", "Parasite"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"{uninstall}\{name}", 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        except Exception:
            pass

def _schedule_restart() -> bool:
    """Spawn a detached helper that relaunches Parasite after this process exits.

    The new instance cannot start while the current one is still alive because
    of the single-instance mutex, so a small batch file waits for this PID to
    exit and then starts Parasite again.
    """
    import os
    import subprocess
    import tempfile

    try:
        pid = os.getpid()
        if getattr(sys, 'frozen', False):
            exe_path = Path(sys.executable).resolve()
            workdir = exe_path.parent
            launch_cmd = f'start "" /D "{workdir}" "{exe_path}"'
        else:
            # Development mode: relaunch `python main.py` from the project root
            exe_path = Path(sys.executable).resolve()
            workdir = Path(__file__).parent.parent
            launch_cmd = f'start "" /D "{workdir}" "{exe_path}" "main.py"'

        batch_path = Path(tempfile.gettempdir()) / f"parasite_restart_{pid}.bat"

        batch_content = (
            "@echo off\n"
            "setlocal enableextensions\n"
            f'set "TARGET_PID={pid}"\n'
            ":wait\n"
            'tasklist /FI "PID eq %TARGET_PID%" /NH 2>NUL | find /I "%TARGET_PID%" >NUL\n'
            'if not errorlevel 1 (\n'
            '    ping 127.0.0.1 -n 2 >NUL\n'
            '    goto wait\n'
            ')\n'
            f"{launch_cmd}\n"
            'del "%~f0" >NUL 2>&1\n'
            "exit\n"
        )
        batch_path.write_text(batch_content, encoding="utf-8")

        subprocess.Popen(
            ["cmd", "/c", str(batch_path)],
            close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        log.info(f"Restart scheduled via {batch_path}")
        try:
            pengu_loader.keep_on_for_restart()
        except Exception as e:
            log.debug(f"Could not keep Pengu on for the restart: {e}")
        return True
    except Exception as e:
        log.error(f"Failed to schedule restart: {e}")
        return False

def _restore_game_files_left_patched() -> None:
    """Parasite runs alone now: put back the game's own bytes a Parasite that was killed
    or crashed left patched (WadAlignBackend.recover_at_startup)."""
    try:
        from injection.core.backend import WadAlignBackend
        WadAlignBackend.recover_at_startup()
    except Exception as e:  # noqa: BLE001 - never stops Parasite from starting
        log.error(f"[BACKEND] Startup restore failed: {e}")


def _remove_unpacked_mods_while_alone() -> None:
    """Remove the .modpkg copies earlier reads left unpacked: Parasite runs alone
    now and nothing has read a mod yet, so none is being unpacked."""
    remove_unpacked_leftovers()


def run_league_unlock(args: Optional[argparse.Namespace] = None,
                      injection_threshold: Optional[float] = None) -> None:
    """Run the core Parasite application startup and main loop."""
    # Check for single instance before doing anything else
    check_single_instance()
    _remove_unpacked_mods_while_alone()

    # Keep the Windows "Apps & features" version in sync after auto-updates
    _update_registry_version()

    # Safety net: recover a previous session before startup. If League still owns
    # the loaded module, cleanup_if_dirty adopts the active session instead.
    pengu_loader.cleanup_if_dirty()

    # Parse arguments if they were not provided
    if args is None:
        args = setup_arguments()
    
    # Setup logging and cleanup
    setup_logging_and_cleanup(args)

    # Still alone (no thread started yet), and now logged
    _restore_game_files_left_patched()

    # Initialize system tray manager immediately to hide console
    tray_manager = initialize_tray_manager(args)
    
    # Initialize app status manager
    app_status = AppStatus(tray_manager)
    log_success(log, "App status manager initialized", "")
    
    # Check initial status (will show locked until all components are ready)
    app_status.update_status(force=True)

    # Mods an earlier Parasite stored as folders become archives, as Parasite stores
    # them now. Before anything else starts: no injection, import or mod list
    # may touch a folder while it is converted
    convert_stored_mods(tray_manager)

    # Start with Windows is on by default, set once on the first run
    from launcher.autostart_default import apply_autostart_default
    apply_autostart_default()

    # Open League through Parasite Offline so the player can appear offline
    from launcher.parasite_offline import start_league_through_parasite_offline
    start_league_through_parasite_offline()

    # Initialize core components
    lcu, skin_scraper, state, injection_manager = initialize_core_components(args, injection_threshold)
    
    # Configure skin writing based on the final injection threshold (seconds → ms)
    state.skin_write_ms = max(0, int(injection_manager.injection_threshold * 1000))
    state.inject_batch = getattr(args, 'inject_batch', state.inject_batch) or state.inject_batch
    
    # Create LCU disconnection handler
    on_lcu_disconnected = create_lcu_disconnection_handler(state, skin_scraper, app_status)

    # Create LCU reconnection handler. Pengu remains active across account swaps;
    # the newly created League client process is covered by the existing IFEO
    # registration, so no loader or client restart is necessary here.
    def on_lcu_reconnected():
        log.info("[Main] LCU reconnected after account swap - keeping Pengu Loader active...")
        try:
            _setup_pengu_and_injection(lcu, injection_manager, activate_pengu=False)
        except Exception as e:
            log.warning(f"[Main] Failed to re-initialize after reconnection: {e}")

    # Update tray manager quit callback now that state is available
    if tray_manager:
        def updated_tray_quit_callback():
            """Callback for tray quit - set the shared state stop flag"""
            log.info("Setting stop flag from tray quit")
            log.debug(f"[DEBUG] State before setting stop: {state.stop}")
            state.stop = True
            log.debug(f"[DEBUG] State after setting stop: {state.stop}")
            log.info("Stop flag set - main loop should exit")
            
            # Immediately try to trigger any pending console operations that might be blocking
            if sys.platform == "win32":
                try:
                    # Force a console input check to unblock any stuck operations
                    import msvcrt  # Windows-only module
                    if msvcrt.kbhit():
                        msvcrt.getch()  # Consume any pending input
                except (ImportError, OSError) as e:
                    log.debug(f"Console input check failed: {e}")
            
            # Add a timeout to force quit if main loop doesn't exit
            def force_quit_timeout():
                import time
                from .core.signals import force_quit_handler
                time.sleep(MAIN_LOOP_FORCE_QUIT_TIMEOUT_S)
                from .core.state import get_app_state
                app_state = get_app_state()
                if not app_state.shutting_down:
                    log.warning(f"Main loop did not exit within {MAIN_LOOP_FORCE_QUIT_TIMEOUT_S}s - forcing quit")
                    force_quit_handler()
            
            timeout_thread = create_daemon_thread(target=force_quit_timeout, 
                                                 name="ForceQuitTimeout")
            timeout_thread.start()
        
        tray_manager.quit_callback = updated_tray_quit_callback

        def updated_tray_restart_callback():
            """Callback for tray restart - relaunch Parasite after this process exits"""
            log.info("Restart requested from tray - scheduling relaunch")
            if not _schedule_restart():
                log.warning("Restart scheduling failed; Parasite will quit without relaunching")
            state.stop = True
            log.info("Stop flag set - main loop should exit before relaunch")

            # Immediately try to trigger any pending console operations that might be blocking
            if sys.platform == "win32":
                try:
                    # Force a console input check to unblock any stuck operations
                    import msvcrt  # Windows-only module
                    if msvcrt.kbhit():
                        msvcrt.getch()  # Consume any pending input
                except (ImportError, OSError) as e:
                    log.debug(f"Console input check failed: {e}")

            # Add a timeout to force quit if main loop doesn't exit
            def force_quit_timeout():
                import time
                from .core.signals import force_quit_handler
                time.sleep(MAIN_LOOP_FORCE_QUIT_TIMEOUT_S)
                from .core.state import get_app_state
                app_state = get_app_state()
                if not app_state.shutting_down:
                    log.warning(f"Main loop did not exit within {MAIN_LOOP_FORCE_QUIT_TIMEOUT_S}s - forcing quit")
                    force_quit_handler()

            timeout_thread = create_daemon_thread(target=force_quit_timeout,
                                                 name="ForceQuitTimeout")
            timeout_thread.start()

        tray_manager.restart_callback = updated_tray_restart_callback

        # The desktop hub takes over from the launcher and uses the tray's quit and restart
        from launcher.parasite_hub import attach as attach_hub
        attach_hub(tray_manager)

        # A Quit or Restart clicked while Parasite was starting runs now
        tray_manager.run_pending_request()

    # Stopped while starting (a Quit or Restart clicked then): end before the
    # threads start and Pengu's activation restarts a running client
    if state.stop:
        perform_cleanup(state, ThreadManager(), tray_manager, injection_manager)
        return
    
    # Initialize threads (this starts the WebSocket server)
    thread_manager, t_phase, t_ui, t_ws, t_lcu_monitor = initialize_threads(
        lcu, state, args, injection_manager, skin_scraper, app_status, on_lcu_disconnected, on_lcu_reconnected
    )

    # Activate Pengu now rather than once a client runs: a client started after
    # Parasite then loads the plugins itself instead of starting without them and
    # waiting for a restart. A running client is restarted (the bridge is up).
    log.info("Activating Pengu Loader...")
    pengu_active = pengu_loader.activate_on_start(get_config_option("General", "clientPath"))
    if not pengu_active:
        log.warning("Pengu Loader could not be activated yet; retrying once the client is up")

    # Wait for WebSocket status to be active before setting up the injection system
    log.info("Waiting for WebSocket status to be active...")
    while not t_ws.connection.is_connected:
        time.sleep(0.1)

    log.info("WebSocket status is active, proceeding with Pengu Loader and injection system setup")

    # A restart the client refused while it was still starting goes through now
    pengu_loader.retry_deferred_restart()

    # Setup Pengu Loader and injection system (LCU is already connected when WebSocket is active)
    _setup_pengu_and_injection(lcu, injection_manager, activate_pengu=not pengu_active)

    from utils.integration.startup_verifier import StartupInjectionVerifier
    verifier = StartupInjectionVerifier(lcu, state, t_ui.websocket_server, _warn_pengu_injection_failed)
    thread_manager.register("Startup injection verifier", verifier, stop_method=verifier.stop)
    verifier.start()
    
    # Run main loop
    try:
        run_main_loop(state, skin_scraper)
    finally:
        # Perform cleanup
        perform_cleanup(state, thread_manager, tray_manager, injection_manager)


def main() -> None:
    """Program entry point that prepares and launches Parasite."""
    # The desktop hub window runs as a second Parasite process (pywebview needs a main thread).
    # Only that process loads the hub here: any other start (the uninstaller's
    # --remove-ltk-mods...) goes through Parasite's own flags first, as in Rose
    if "--parasite-hub-window" in sys.argv:
        from launcher.parasite_hub_shell import main_if_window
        if main_if_window():
            return
    args = setup_arguments()
    if sys.platform == "win32":
        check_single_instance()
        if not args.dev:
            try:
                from launcher import run_launcher
                run_launcher(
                    dev_mode=args.dev,
                    test_download_fail=getattr(args, 'test_download_fail', False),
                    sync_skins=getattr(args, 'download_skins', True),
                )
            except ModuleNotFoundError as err:
                print(f"[Launcher] Unable to import launcher module: {err}")
            except Exception as err:  # noqa: BLE001
                print(f"[Launcher] Launcher encountered an error: {err}")

    run_league_unlock(args=args)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # Top-level exception handler to catch any unhandled crashes
        import traceback
        import ctypes
        try:
            from utils.core.issue_reporter import report_issue
            report_issue(
                "FATAL_CRASH",
                "error",
                "Parasite crashed unexpectedly.",
                details={"type": type(e).__name__, "error": str(e)},
                hint="Check %LOCALAPPDATA%\\Parasite\\logs\\ for details.",
            )
        except Exception:
            pass
        
        error_msg = f"""
================================================================================
FATAL ERROR - Parasite Crashed
================================================================================
Error: {e}
Type: {type(e).__name__}

Traceback:
{traceback.format_exc()}
================================================================================

This error has been logged. Please report this issue with the log file.
Log location: Check %LOCALAPPDATA%\\Parasite\\logs\\
================================================================================
"""
        
        # Try to log the error
        try:
            log = get_logger()
            log.error(error_msg)
        except (AttributeError, RuntimeError, OSError) as e:
            # If logging fails, print to stderr
            print(error_msg, file=sys.stderr)
            print(f"Logging system error: {e}", file=sys.stderr)
        
        # Show error dialog on Windows
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.MessageBoxW(
                    0,
                    f"Parasite beklenmeyen bir hatayla kapandı:\n\n{str(e)}\n\nHata türü: {type(e).__name__}\n\nKayıt dosyasına bak:\n%LOCALAPPDATA%\\Parasite\\logs\\",
                    "Parasite - Ölümcül hata",
                    0x50010  # MB_OK | MB_ICONERROR | MB_SETFOREGROUND | MB_TOPMOST
                )
            except Exception:
                pass
        
        sys.exit(1)
