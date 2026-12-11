# Parasite on top of Rose

Parasite is built on [Rose](https://github.com/Alban1911/Rose) 1.6.3 (MIT), and no longer
follows Rose's releases: it needs nothing from Rose to build, release or run.

- The Rose base is kept in this repo, on the `rose-base` branch (Rose 1.6.3, unchanged).
- `sync.py` rebuilds every file outside `.github/` and `parasite/` from that base:
  Rose → Parasite renaming, GitHub links pointed at this repo, the Pengu
  `core.dll` labels, then `overlay/` and the `EDITS` list.
- `overlay/` holds Parasite's own files, copied as-is.
- The skin library players download is in this repo too: the `skins` branch (skins/,
  classic/, resources/) and its `manifest.json` on `skins-manifest`
  (`utils/download/skin_sync.py`). `.github/workflows/skins-mirror.yml` copies new skins from
  LeagueSkins once a day while it exists; without it, the library stays as it is.

`.github/workflows/release.yml` ("Release Parasite") runs every 3 hours: when main has
Parasite changes the latest release doesn't, it runs `sync.py` on `rose-base`, tests,
builds the installer and publishes `vX.Y` here. Installed copies of Parasite then update
themselves.

## Shipping Parasite fixes

`parasite_version.txt` holds Parasite's version (e.g. `2.1`), sync stamps it into
Parasite, and the release workflow publishes `v2.1`, which installed copies offer as an
update. Raise it (`2.2`) to ship a fix; a change pushed without raising it is released
as the next version by the workflow itself.

## Changing Parasite

Edits made directly to Rose-derived files are overwritten by the next sync.
Put new files in `overlay/`, and changes to Rose files in `EDITS` in `sync.py`.

To check locally:

```
git fetch --no-tags origin refs/heads/rose-base:refs/rose/base
python parasite/sync.py refs/rose/base
git status   # should show only the changes you meant to make
```

## Client theme (PARASITE-Theme)

`overlay/Pengu Loader/plugins/PARASITE-Theme` is the MIT-licensed
[Elaina theme](https://github.com/Elaina69/Elaina-theme) renamed to Parasite, built
by `theme/build_theme.py` from the release zip and the matching
`elaina-theme-data` npm package. The script swaps the remote data module
(tracking, cloud backup) for the stub in `theme/data`, replaces the Elaina
artwork with Parasite's (`theme/art` holds the default wallpaper) and fails if any
"Elaina" is left. To move to a new Elaina release:

```
python parasite/theme/build_theme.py ElainaV4.zip elaina-theme-data-X.Y.Z.tgz
```

## Appearing offline (Parasite Offline)

`offline/` holds Parasite Offline, a renamed Deceive (GPL-3.0) that Parasite uses to
start League so players can appear offline. See `offline/README.md`.

## Lobby Reveal and reveal updates

Lobby Reveal follows [reveal](https://github.com/steele123/reveal) with its own
code. `.github/workflows/reveal-watch.yml` checks reveal daily and opens an issue
when it has changes past `reveal_version.txt`; port them, then update that file.

## When an automatic update fails

The workflow opens an issue and releases nothing. Usually Rose changed code
that an `EDITS` entry looks for: update that entry, push, then re-run the
workflow from the Actions tab.
