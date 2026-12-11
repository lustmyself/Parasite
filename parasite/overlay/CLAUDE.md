# Working on Parasite

> Parasite is Lust (`lustmyself/Lust`) renamed and moved to Rose 1.6.3, and **independent of Rose since
> 2.22**: the Rose base is the `rose-base` branch of this repo (never fetch from Alban1911/Rose), the skin
> library is the `skins` / `skins-manifest` branches here (`skins-mirror.yml` copies new skins from
> LeagueSkins while it exists), and fixes to Rose's code are Parasite's own (`EDITS`/overlay).
> Rose's skin injection is kept as is: since Rose 1.6 it writes skins and mods into the game's WADs on disk before a game and
> restores them after (`injection/wadalign`), with no LTK Manager. A mod must be *placed* for the game
> version first; Parasite's hub mods and custom skins are placed by `launcher/parasite_placement.py`.
> The default Rift builds its mod with Rose 1.5.10's PROP/WAD code, vendored as `launcher/parasite_rift_*.py`. core.dll reads `%LOCALAPPDATA%\Parasite\cf.ini`
> ("Parasite" is longer than "Rose", see `patch_core_dll`), so Parasite's settings file is `cf.ini`.

Parasite is a rebrand of [Rose](https://github.com/Alban1911/Rose) (League of Legends skin changer) with its own
features: the desktop hub, Parasite Offline, custom skins, skin sharing, the PARASITE client theme, Spotify, settings.
Repo: `lustmyself/Parasite`. The owner writes in Turkish: answer in Turkish, keep it short, work
autonomously, and show a preview (screenshot) before publishing UI changes.

## The one rule: everything Parasite changes lives in `parasite/`

Every file outside `parasite/` and `.github/` is regenerated from a Rose release by `parasite/sync.py`.
Editing those files directly is lost on the next sync.

- `parasite/overlay/` — Parasite's own files, copied over Rose's tree (including this file).
- `parasite/sync.py` — `EDITS` (exact text replacements in Rose's files), `REMOVE` (Rose paths Parasite drops),
  core.dll byte patches (same length only). Sync starts from a fresh Rose extract every time, so every `old`
  must match exactly once, or sync fails.
- `parasite/turkish.py` — Parasite is Turkish only (no English to choose): `TURKISH` replaces the English texts
  players see in Rose's files (dialogs, tray, installer, Pengu Loader's window), `LOCALE_TR` fills Rose's tr.json.
  Every new text players see is Turkish; logs, code and developer-only text stay English.
- `parasite/theme/build_theme.py` — builds the PARASITE client theme from Elaina (MIT); theme changes are `PATCHES` there.
- `parasite/offline/build_offline.py` — builds Parasite Offline (`ParasiteOffline.exe`) from Deceive (GPL-3.0).
- `parasite/relay/` — Parasite's party relay (Cloudflare Worker) for skin sharing; it serves Rose 1.5.7's party
  protocol 2 next to protocol 1 (Lust, Parasite ≤ 2.10). See `parasite/relay/README.md` before deploying.

## Every change

```bash
python parasite/sync.py refs/rose/base       # rebuild the tree (fetch rose-base first, see below)
git restore assets/icon.ico               # sync rewrites it; keep Parasite's
```

Then run the tests (CI runs the same):

```bash
for s in test $(for d in */; do [ -d "${d}tests" ] && echo "${d}tests"; done); do python -W ignore -m unittest discover -s $s -t . -q; done
python -m ruff check . --select E9,F63,F7,F82
```

## Shipping a release

1. Bump `parasite/parasite_version.txt` (`2.1` → `2.2`).
2. Add the release's lines at the top of `parasite/overlay/Pengu Loader/plugins/PARASITE-News/whats-new.json`
   (`version`, `en`, `tr`).
3. Sync, commit, push, then `gh workflow run "Release Parasite" -R lustmyself/Parasite`
   (always pass `-R lustmyself/Parasite`). CI builds and publishes `v2.N` with `SHA256SUMS`.
4. Installed copies update themselves: silently while League is closed (`launcher/parasite_autoupdate.py`).
   They install only a package whose SHA-256 GitHub publishes (asset digest, else `SHA256SUMS`;
   `launcher/parasite_integrity.py`), from an admin-only folder.
   The update script that runs is the *old* version's, so an update-script fix helps from the next release on.

## A fresh machine

- Python 3.12+ (`pip install -r requirements.txt`), Node (for `node --check` on plugin JS), `gh auth login`.
- The Rose base: `git fetch --no-tags origin "refs/heads/rose-base:refs/rose/base"` (Rose 1.6.3, kept here).
- `party/network/relay_config.py` (gitignored) must exist: `RELAY_URL = ""`.
- Theme sources (only to rebuild the theme), as `.github/workflows/builds-check.yml` does:
  `ElainaV4.zip` from the Elaina69/Elaina-theme release in `parasite/elaina_version.txt`, and
  `https://registry.npmjs.org/elaina-theme-data/-/elaina-theme-data-<version>.tgz`; then
  `python parasite/theme/build_theme.py ElainaV4.zip data.tgz` and
  `git restore "parasite/overlay/Pengu Loader/plugins/PARASITE-Theme/assets/icon/mouse-cursor.png"`.
- Parasite Offline: Deceive at the tag in `parasite/deceive_version.txt`, `python parasite/offline/build_offline.py <Deceive>`
  (needs the .NET SDK). The Windows build is the reference: `builds-check.yml` builds it on Windows and checks
  that the committed exe is exactly that build (if not, commit the exe from the run's artifact).

## How Parasite is put together (Parasite's own parts)

- Desktop hub: `launcher/parasite_hub.py` (state + actions), `parasite_hub_server.py` (token-protected HTTP on
  127.0.0.1:47823+), `parasite_hub_web.py` (the page), `parasite_hub_shell.py` (WebView2 window as
  `Parasite.exe --parasite-hub-window <url> --parasite-parent <pid>`), `parasite_hub_window.py` (Tk fallback).
- `parasite_hero.py` (welcome card: Riot ID, rank, last match, LP cutoffs from replays.lol),
  `parasite_media.py` (Spotify now playing: winrt + pycaw; COM must be multithreaded), `parasite_spotify.py`
  (Spicetify themes), `parasite_settings.py` (Settings tab, `hub-settings.json`), `parasite_perf.py`
  (performance mode during a match), `parasite_share.py` (skin sharing through the relay),
  `parasite_autoupdate.py`, `parasite_integrity.py`, `parasite_cleanup.py`, `parasite_rose.py`, `parasite_offline.py`.
- Client side: `Pengu Loader/plugins/PARASITE-*` (PARASITE-Theme is generated by build_theme.py).

## Things that bit us

- Write multi-line patches as Python scripts with the Write tool, not shell heredocs (backslashes and
  line continuations get mangled).
- An `EDITS` entry with an empty replacement works, but prefer a short comment as the replacement.
- `EDITS` run in order: an anchor added by an earlier entry is only there for later ones.
- pywebview hands the page every public attribute of `js_api`: keep the window private (`_window`), or it
  reads WebView2 controls from the wrong thread and the window locks up.
- The client caches match history by the range asked last and shows it in its own Match History: ask for 0-19.
- Restarts keep Pengu Loader on (`pengu_loader.keep_on_for_restart`); Pengu can't be switched on while League runs.
- Never pop windows over the owner's game; test windows hidden. Never run old Parasite uninstallers
  (they delete `%LOCALAPPDATA%\Parasite`). Never uninstall Rose silently.
