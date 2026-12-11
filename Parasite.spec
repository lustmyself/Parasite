# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Parasite
Builds a standalone executable with Windows UI API support
"""

import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
from pathlib import Path

block_cipher = None

# Collect all data files for packages that need them
datas = []

# Assets folder - verify and add entire directory
import os
if Path('assets').exists() and Path('assets').is_dir():
    asset_files = os.listdir('assets')
    if asset_files:
        # Add entire assets folder (preserves directory structure)
        datas += [('assets', 'assets')]
        print(f"[OK] Assets directory found with {len(asset_files)} files: {', '.join(asset_files)}")
    else:
        print("[WARNING] Assets directory is empty")
else:
    print("[WARNING] Assets directory not found")

# Icons have been moved to assets folder, no separate icons directory needed

# The tray collector ships within assets, using the same frozen path resolver.
if not Path('assets/diagnostics/Diagnose-Parasite.ps1').is_file():
    raise RuntimeError("Startup diagnostic collector is missing from assets/diagnostics.")

import os

# Base list for PyInstaller binaries: Parasite Offline only (built by parasite/offline/build_offline.py)
binaries = [('injection/tools/ParasiteOffline.exe', 'injection/tools')]

# The Global.wad.client slots custom mods may borrow (scripts/build_host_slots.py)
if not Path('injection/wadalign/host_slots.json').is_file():
    raise RuntimeError("injection/wadalign/host_slots.json is missing: run scripts/build_host_slots.py.")
datas += [('injection/wadalign/host_slots.json', 'injection/wadalign')]

# ParasiteOffline.exe is GPL-3.0 (Deceive): its license and where its source is
datas += [('injection/tools/ParasiteOffline-LICENSE.txt', 'injection/tools'),
          ('injection/tools/ParasiteOffline-NOTICE.txt', 'injection/tools')]

# Add mods_map.json
if Path('injection/mods_map.json').exists():
    datas += [('injection/mods_map.json', 'injection')]
else:
    print("[WARNING] injection/mods_map.json not found")

# Collect Pillow data files (fonts, etc.) to prevent version mismatch issues
try:
    pillow_datas = collect_data_files('PIL')
    if pillow_datas:
        datas += pillow_datas
        print(f"[OK] Collected {len(pillow_datas)} Pillow data files")
except Exception as e:
    print(f"[WARNING] Could not collect Pillow data files: {e}")

# pywebview's WebView2 DLLs for the desktop hub window
try:
    webview_datas = collect_data_files('webview')
    datas += webview_datas
    print(f"[OK] Collected {len(webview_datas)} pywebview data files")
except Exception as e:
    print(f"[WARNING] Could not collect pywebview data files: {e}")

# Include the source-built Pengu Loader runtime used for Parasite activation/deactivation
# Runtime-generated files (logs, per-user state) must be excluded so they don't
# leak local test data into the shipped installer.
pengu_loader_dir = Path('Pengu Loader')
PENGU_LOADER_EXCLUDED_ROOT_NAMES = {
    'config',
    'datastore',
}

def _pengu_path_excluded(rel_path: Path) -> bool:
    name = rel_path.name.lower()

    if rel_path.parts and rel_path.parts[0].lower() in PENGU_LOADER_EXCLUDED_ROOT_NAMES:
        return True

    return name.endswith('.log') or name.endswith('.log.old')

if pengu_loader_dir.exists() and pengu_loader_dir.is_dir():
    if not (pengu_loader_dir / 'Pengu Loader.exe').exists():
        raise RuntimeError("Source-built Pengu Loader.exe is missing. Run scripts/build_pyinstaller.py first.")

    bundled_count = 0
    skipped = []
    for src in pengu_loader_dir.rglob('*'):
        if not src.is_file():
            continue
        rel = src.relative_to(pengu_loader_dir)
        if _pengu_path_excluded(rel):
            skipped.append(str(rel))
            continue
        dest_dir = (Path('Pengu Loader') / rel).parent
        datas += [(str(src), str(dest_dir))]
        bundled_count += 1
    print(f"[OK] Pengu Loader directory bundled ({bundled_count} files)")
    if skipped:
        print(f"[INFO] Skipped runtime/local files: {', '.join(skipped)}")
else:
    print("[WARNING] Pengu Loader directory not found – Pengu features will be disabled")

# Hidden imports - modules PyInstaller might not detect
hiddenimports = [
    # Main package modules
    'main',
    'main.setup',
    'main.setup.console',
    'main.setup.arguments',
    'main.setup.initialization',
    'main.core',
    'main.core.state',
    'main.core.lockfile',
    'main.core.signals',
    'main.core.initialization',
    'main.core.threads',
    'main.core.lcu_handler',
    'main.core.cleanup',
    'main.runtime',
    'main.runtime.loop',
    # Core app modules
    'injection',
    'injection.classic',
    'injection.core',
    'injection.core.backend',
    'injection.core.injector',
    'injection.core.manager',
    'injection.game',
    'injection.game.game_monitor',
    'injection.game.game_detector',
    'injection.config',
    'injection.config.config_manager',
    'injection.config.threshold_manager',
    'injection.mods',
    'injection.mods.mod_manager',
    'injection.mods.zip_resolver',
    'injection.wadalign',
    'injection.wadalign.bintree',
    'injection.wadalign.build',
    'injection.wadalign.gamedata',
    'injection.wadalign.mods',
    'injection.wadalign.objindex',
    'injection.wadalign.patch',
    'injection.wadalign.plans',
    'injection.wadalign.propbin',
    'injection.wadalign.wad',
    'injection.wadalign.xxh3_align',
    'yaml',
    'lcu',
    'lcu.core',
    'lcu.core.client',
    'lcu.core.lcu_api',
    'lcu.core.lcu_connection',
    'lcu.core.lockfile',
    'lcu.data',
    'lcu.data.skin_scraper',
    'lcu.data.skin_cache',
    'lcu.data.types',
    'lcu.data.utils',
    'lcu.features',
    'lcu.features.lcu_properties',
    'lcu.features.lcu_skin_selection',
    'lcu.features.lcu_game_mode',
    'lcu.features.lcu_swiftplay',
    'lcu.features.lobby_reveal',
    'pengu',
    'pengu.core',
    'pengu.core.skin_monitor',
    'pengu.core.websocket_server',
    'pengu.core.http_handler',
    'pengu.communication',
    'pengu.communication.message_handler',
    'pengu.communication.broadcaster',
    'pengu.processing',
    'pengu.processing.skin_processor',
    'pengu.processing.skin_mapping',
    'pengu.processing.flow_controller',
    'state',
    'state.core',
    'state.core.app_status',
    'state.core.shared_state',
    'threads',
    'threads.core',
    'threads.core.phase_thread',
    'threads.core.websocket_thread',
    'threads.core.lcu_monitor_thread',
    'threads.core.lobby_reveal_thread',
    'threads.handlers',
    'threads.handlers.champ_thread',
    'threads.handlers.champion_lock_handler',
    'threads.handlers.game_mode_detector',
    'threads.handlers.injection_trigger',
    'threads.handlers.lobby_processor',
    'threads.handlers.phase_handler',
    'threads.handlers.swiftplay_handler',
    'threads.utilities',
    'threads.utilities.loadout_ticker',
    'threads.utilities.timer_manager',
    'threads.utilities.skin_name_resolver',
    'threads.websocket',
    'threads.websocket.websocket_connection',
    'threads.websocket.websocket_event_handler',
    'utils',
    'utils.core',
    'utils.core.logging',
    'utils.core.paths',
    'utils.core.startup_diagnostics',
    'utils.core.utilities',
    'utils.core.validation',
    'utils.core.normalization',
    'utils.core.historic',
    'utils.core.modpkg',
    'utils.system',
    'utils.system.admin_utils',
    'utils.system.folder_watch',
    'utils.system.win32_base',
    'utils.system.window_utils',
    'utils.system.resolution_utils',
    'utils.download',
    'utils.download.repo_downloader',
    'utils.download.skin_downloader',
    'utils.download.smart_skin_downloader',
    'utils.integration',
    'utils.integration.tray_manager',
    'utils.integration.diagnostics_progress',
    'utils.integration.tray_settings',
    'utils.integration.pengu_loader',
    'utils.integration.startup_verifier',
    'utils.threading',
    'utils.threading.thread_manager',
    'ui',
    'ui.core',
    'ui.core.user_interface',
    'ui.core.lifecycle_manager',
    'ui.chroma',
    'ui.chroma.panel',
    'ui.chroma.preview_manager',
    'ui.chroma.selector',
    'ui.chroma.ui',
    'ui.chroma.selection_handler',
    'ui.chroma.special_cases',
    'ui.handlers',
    'ui.handlers.historic_mode_handler',
    'ui.handlers.randomization_handler',
    'ui.handlers.skin_display_handler',
    
    # Launcher module
    'launcher',
    'launcher.core',
    'launcher.parasite_autoupdate',
    'launcher.parasite_cleanup',
    'launcher.parasite_hero',
    'launcher.parasite_integrity',
    'launcher.parasite_hub_server',
    'launcher.parasite_hub_shell',
    'launcher.parasite_hub_web',
    'launcher.parasite_rose',
    'webview',
    'webview.platforms.edgechromium',
    'webview.platforms.winforms',
    'clr',
    'clr_loader',
    'pengu.communication.parasite_custom_skins',
    'launcher.parasite_hub',
    'launcher.parasite_settings',
    'launcher.parasite_media',
    'launcher.parasite_perf',
    'winrt.windows.foundation',
    'winrt.windows.foundation.collections',
    'winrt.windows.media.control',
    'winrt.windows.storage.streams',
    'comtypes',
    'pycaw.pycaw',
    'launcher.parasite_hub_window',
    'launcher.parasite_spotify',
    'tkinter',
    'launcher.parasite_offline',
    'launcher.parasite_maps',
    'launcher.parasite_default_rift',
    'launcher.parasite_rift_propbin',
    'launcher.parasite_rift_wad',
    'launcher.parasite_league_path',
    'launcher.parasite_fonts',
    'launcher.parasite_client',
    'launcher.parasite_auto',
    'launcher.parasite_counters',
    'launcher.parasite_lobby',
    'launcher.parasite_wallpaper',
    'launcher.parasite_discord',
    'launcher.parasite_profile',
    'launcher.parasite_icon',
    'launcher.autostart_default',
    'pengu.communication.parasite_assets',
    'launcher.core.launcher',
    'launcher.sequences',
    'launcher.sequences.game_index_sequence',
    'launcher.sequences.skin_sync_sequence',
    'launcher.ui',
    'launcher.ui.update_dialog',
    'launcher.update',
    'launcher.update.github_client',
    'launcher.update.update_downloader',
    'launcher.update.update_installer',
    'launcher.update.update_sequence',
    'launcher.updater',
    
    # Image processing (PIL/Pillow)
    'PIL',
    'PIL.Image',
    'PIL.ImageDraw',
    'PIL.ImageFont',
    # Pillow compiled extensions (fixes version mismatch issues)
    'PIL._imaging',
    'PIL._imagingtk',
    'PIL._tkinter_finder',
    
    # Networking
    'requests',
    'urllib3',
    # A SOCKS system proxy (#454): requests loads it through urllib3's contrib
    'socks',
    'urllib3.contrib.socks',
    'websocket',
    'websockets',

    # Party mode (WebSocket relay)
    'party',
    'party.core',
    'party.core.party_manager',
    'party.core.party_state',
    'party.core.party_storage',
    'party.network',
    'party.network.peer_connection',
    'party.network.ws_relay',
    'party.protocol',
    'party.protocol.message_types',
    'party.protocol.token_codec',
    'party.discovery',
    'party.discovery.custom_mods',
    'party.discovery.lobby_matcher',
    'party.discovery.skin_collector',
    'party.integration',
    'party.integration.injection_hook',
    'party.network.relay_config',
    'launcher.parasite_share',
    'launcher.parasite_placement',
    'certifi',
    
    # System tray
    'pystray',
    'pystray._win32',
    
    # Native dialogs and settings (already covered by utils.integration and utils.system above)
    
    # Other dependencies
    'psutil',
    'xxhash',  # .modpkg checksums
    'zstandard',  # .modpkg compression
    'numpy',  # the injection solves the slots' checksums with it
    'numpy._core._exceptions',  # imported by numpy's C core, unseen by PyInstaller 6.3
    'yaml',  # a mod's GameData edits
    
    # Top-level modules
    'config',
]

# Exclusions - modules we don't need (reduces size and build time)
excludes = [
    'matplotlib',
    'pytest',
    'setuptools',
    'pip',
    'wheel',
    'PySide2',
    'PySide6',
    # Exclude removed packages
    'easyocr',
    'torch',
    'torchvision',
    'cv2',
    'scipy',
    'mss',
    # Exclude heavy data science packages we don't use
    'pandas',
    'pyarrow',
    'statsmodels',
    'patsy',
    'tables',
    'openpyxl',
    'xlrd',
    'xlwt',
    'sqlalchemy',
    # Exclude Jupyter/notebook packages
    'IPython',
    'jupyter',
    'notebook',
    'nbformat',
    'nbconvert',
    # Exclude documentation/development tools
    'sphinx',
    'docutils',
    'jinja2',
    'pygments',
    'black',
    'mypy',
    # Exclude distributed computing packages
    'dask',
    'distributed',
    'numba',
    'llvmlite',
    # Exclude plotting packages
    'plotly',
    'bokeh',
    'panel',
    'holoviews',
    'pyviz_comms',
    'markdown',
    # Exclude cloud/AWS packages
    'botocore',
    'boto3',
    's3transfer',
    # Exclude old P2P/test modules (replaced by WebSocket relay)
    'miniupnpc',
    'test_party_punch',
    'test_party_relay',
    'relay_server',
]

a = Analysis(
    ['main.py'],
    pathex=[str(Path.cwd())],  # Add current directory to Python path
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Parasite: version info for Parasite.exe (antivirus heuristics distrust exes without any)
import re as _re
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct,
)
_parasite_version = _re.search(r'APP_VERSION = "([^"]+)"', Path('config.py').read_text(encoding='utf-8')).group(1)
_parasite_numbers = tuple((list(map(int, _re.findall(r'\d+', _parasite_version))) + [0, 0, 0, 0])[:4])
parasite_version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_parasite_numbers, prodvers=_parasite_numbers),
    kids=[
        StringFileInfo([StringTable('040904B0', [
            StringStruct('CompanyName', 'Parasite Team'),
            StringStruct('FileDescription', 'Parasite'),
            StringStruct('FileVersion', _parasite_version),
            StringStruct('InternalName', 'Parasite'),
            StringStruct('LegalCopyright', 'Parasite Team, MIT License'),
            StringStruct('OriginalFilename', 'Parasite.exe'),
            StringStruct('ProductName', 'Parasite'),
            StringStruct('ProductVersion', _parasite_version),
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])]),
    ],
)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Parasite',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # Don't use UPX (can cause issues)
    console=False,  # No console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/icon.ico',
    version=parasite_version_info,
    uac_admin=True,  # Request admin rights (required for injection)
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Parasite',
)
