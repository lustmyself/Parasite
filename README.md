<div align="center">

# 💜 Parasite

<img src="./assets/icon.png" alt="Parasite" width="112" height="112">

**Every League of Legends skin, right from champion select.**

[![Installer](https://img.shields.io/badge/Installer-Windows-32A832)](https://github.com/lustmyself/Parasite/releases/latest) [![Downloads](https://img.shields.io/github/downloads/lustmyself/Parasite/total?color=32A832&label=Downloads&cacheSeconds=86400)](https://github.com/lustmyself/Parasite/releases/latest) [![License](https://img.shields.io/badge/License-MIT-C03030)](LICENSE)

</div>

> [!CAUTION]
> Parasite is only distributed through [GitHub Releases](https://github.com/lustmyself/Parasite/releases/latest).

Parasite is a free, open-source skin changer. It sits in the system tray, adds its menus to the League client, and applies the skin you hover in champion select when the game loads. Only you see the skin (and other Parasite users in your lobby), and gameplay doesn't change: Parasite gives **no competitive advantage**.

## Features

- **Every skin, chroma and form**, picked straight from champion select
- **Custom mods**: skins, maps, fonts, announcers, interface, effects and more (`.fantome`, `.zip`, `.modpkg`)
- **Desktop hub**: startup progress, updates, your Riot ID, rank, last match and your server's
  Grandmaster and Challenger LP cutoffs, quick actions and Parasite Offline's status
- **Parasite Offline**: appear offline or on mobile to your friends while you play
- **Custom skins tab**: drop your own `.fantome`, `.zip` or `.modpkg` skins in and switch them
  on per champion; they play on the champion's default skin
- **Spotify themes**: 22 Spicetify themes for the Spotify desktop app, re-applied after
  Spotify updates
- **Silent updates**: new versions download in the background and install while League is closed
- **Lobby Reveal**: your teammates' names and op.gg links in champion select
- **Skin sharing**: Parasite users in your lobby or champ select team see each other's skins and
  profile icons, through Parasite's own relay (`parasite/relay`)
- **Random and Historic** skin picks
- **Turkish**: the hub, the client menus, the installer and Parasite Offline
- **Free**: if you paid for Parasite, you got scammed 💀

## Install

1. Download and run the [**latest Parasite installer**](https://github.com/lustmyself/Parasite/releases/latest).
2. Start Parasite, then hover a skin in champion select.

Nothing else to install.

Parasite needs Windows 10 or 11 and updates itself.

## FAQ

<details>
<summary><b>How does it work?</b></summary>

<br>

Parasite loads its plugins into the League client with [Pengu Loader](https://github.com/PenguLoader/PenguLoader). While you choose in champion select, it prepares your selection in the background. Just before the countdown ends, it takes the skin you hover and your custom mods and writes them into the game's own files, which takes about a tenth of a second. When the game closes, it puts the original files back (or at its next start, if it was closed meanwhile). Nothing runs inside the game, and nothing else needs to be installed.

The moment it takes your selection is the **Injection Threshold** (0.5 seconds before the end by default, 0.35 to 2 in Settings). From then on the **Custom mods** button is greyed out and a change is ignored. See [Architecture](CONTRIBUTING.md#architecture) for the full picture.

</details>

<details>
<summary><b>A mod I picked is missing in my game</b></summary>

<br>

Parasite needs a moment to fit a mod next to the others, a few seconds the first time a skin meets a new set of mods. If you select or deselect mods in the last moments of champion select, a mod can be left out of that game (the skin goes first). Make your choices a few seconds before the end. If it keeps happening on a slower PC, raise the **Injection Threshold**.

When you add a mod, Parasite also tells you if a part of it cannot be applied to this game version.

</details>

<details>
<summary><b>Parasite says some mods need a refresh</b></summary>

<br>

A custom mod is fitted to the game's files once, when you add it. After a new game version, or when an update changed a file the mod uses, it has to be fitted again before it can be selected. Open **Manage custom mods** in Parasite's settings, then **Mods to refresh**, and click **Refresh all**. It takes a few seconds per mod and can be stopped at any time.

</details>

<details>
<summary><b>Parasite doesn't show up in the client, or skins don't load</b></summary>

<br>

Open the **Troubleshooting** panel in Parasite's settings, or right-click the tray icon and choose **Diagnose Parasite startup**. See [docs/troubleshooting.md](docs/troubleshooting.md) for the diagnostic report and for recovering an interrupted update, and open an [issue](https://github.com/lustmyself/Parasite/issues/new/choose) if you're stuck.

</details>

<details>
<summary><b>Does Parasite collect data?</b></summary>

<br>

No. Parasite sends no usage data anywhere: the analytics Rose has are switched off. It talks to GitHub (updates, skins), the League client on your PC, and replays.lol for the LP cutoffs on the welcome card.

</details>

## Contributing

Bug reports, translations and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers how to contribute, then [how Parasite works](CONTRIBUTING.md#architecture).

## Credits

[Pengu Loader](https://github.com/PenguLoader/PenguLoader) (vendored and built with Parasite, see its [license](https://github.com/PenguLoader/PenguLoader/blob/main/LICENSE)) · [CommunityDragon](https://github.com/CommunityDragon/Data)

Parasite is built on [Rose](https://github.com/Alban1911/Rose) (MIT). Its client theme comes from
[Elaina](https://github.com/Elaina69/Elaina-theme) (MIT) and Parasite Offline from
[Deceive](https://github.com/molenzwiebel/Deceive) (GPL-3.0).

## Legal

Parasite is not endorsed by or affiliated with Riot Games. Riot Games and all related properties are trademarks or registered trademarks of Riot Games, Inc. Riot Games does not allow custom skins that reproduce its real skins, which is what Parasite does. Use Parasite at your own risk: its developers are not responsible for any consequence, including account suspensions or bans.

<div align="center">
<br>

**Parasite** · *League, unlocked.*

</div>
