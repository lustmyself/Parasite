# Troubleshooting

Start with the **Troubleshooting** panel in Parasite's settings: it names most problems and how to fix them. If that doesn't help, collect a diagnostic report and open a [bug report](https://github.com/lustmyself/Parasite/issues/new/choose).

## Diagnostic report

Use it when Parasite is missing from the League client or skins don't load.

1. Reproduce the problem, and leave Parasite and League open.
2. Right-click Parasite's tray icon and choose **Diagnose Parasite startup**.
3. A progress window shows the run (**Run in background** hides it). The report folder opens when it is done.

Reports are saved under `%LOCALAPPDATA%\Parasite\logs\diagnostics\Parasite-Diagnostics-<timestamp>-<id>`, apart from the ordinary logs. **Open Logs folder** in the progress window opens them. Each run has:

| File | Content |
| --- | --- |
| `report.txt` | The readable report |
| `report.json` | The same checks, for tools |
| `collector-status.txt` | Whether the run finished, failed, or timed out (after three minutes) |

The collector (Windows PowerShell 5.1, bundled with Parasite) checks Windows and runtime differences, Pengu Loader's configuration and activation, relevant security events, process privileges, the bridge connection, and recent error excerpts. It only reads: it repairs nothing, doesn't restart League, and doesn't change security settings. The only network call is a clock check against `time.windows.com`. Reports are never uploaded.

When reading a report:

- `UNKNOWN` means a check couldn't run.
- A warning is a possible cause, not proof that the injection failed.
- Common credentials and profile paths are redacted, but read the report before you share it.

To run the collector by hand, run `assets\diagnostics\Diagnose-Parasite.ps1` from Parasite's folder. `-SkipNetworkChecks` skips the clock check.

## A mod needs a refresh

Parasite fits a custom mod to the game's files once, when you add it. The mod has to be fitted again after a new game version, or when a game update changed a file the mod uses. Until then it shows **Needs refresh** and cannot be selected, and the Parasite icon in the client carries an amber dot.

1. Open Parasite's settings and click **Manage custom mods**, then **Mods to refresh**.
2. Click **Refresh all**, or **Refresh** on one mod. A mod takes a few seconds, a big skin up to a minute.
3. **Stop** ends the refresh after the mod it is on. The others stay listed for later.

Mods are refreshed outside champion select and games. A refresh that is running when a champion select begins stops by itself.

## A mod is missing in game

- **You changed your mods in the last moments of champion select.** Parasite prepares your selection in the background and writes it at the **Injection Threshold** (0.5 seconds before the end by default). The first time a skin meets a new set of mods, fitting them together takes a few seconds: when there is not enough time left, Parasite applies the skin and the mods that are ready, and leaves the others out of that game. Choose a few seconds before the end. From the threshold on the **Custom mods** button is greyed out and changes are ignored.
- **A part of the mod cannot be applied.** When you add a mod, Parasite says whether a part of it does not fit this game version. Such a mod was usually made for an older game version: ask its author for an update.
- **The mod is for another map.** A map mod is applied on the map it was added for.

On a slower PC, raise the Injection Threshold in Settings.

## The game's files need a repair

Parasite puts the game's original files back when the game closes, or at its next start if it was closed meanwhile. If that could not be done (its saved record was lost, for example after a disk cleanup), the Troubleshooting panel says the game's files need a repair, and Parasite applies nothing until they are repaired: in the Riot Client, open League's settings and choose **Repair**.

## Parasite won't start after an interrupted update

Parasite stages each update beside the installation and keeps the previous version there.

1. Close any Parasite windows.
2. Run `C:\Program Files\Parasite.update\Recover-Parasite.cmd` as administrator. For a custom install folder, it is in the sibling folder named `<install folder>.update`.
3. Open Parasite again.

`update.log` in the same folder records what the recovery did.

Automatic updates keep the uninstaller you already have. To get the latest uninstall rules, install with the newest setup executable. Uninstalling can leave files Parasite didn't install, and the update folder while it holds a recovery snapshot.
