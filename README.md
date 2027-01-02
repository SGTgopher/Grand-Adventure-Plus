# Grand Adventure+

A fan mod of *One Piece: Grand Adventure* (GameCube, USA), with a program that plays it on your PC or builds a disc image for a console or emulator.

**[Download the latest release](https://github.com/SGTgopher/Grand-Adventure-Plus/releases/latest)**

**It contains no game files.** Everything is made on your PC from your own discs.

## What's in the mod

- **Aokiji and Foxy** as playable characters, with their supports
- New stages, among them **Mary Geoise** and **Foxy's ship**
- New costumes, including one for Luffy by Remote_Performer2021
- Japanese or English voices, and the original character names
- A choice of opening movie, optional Anime Colors textures, and widescreen
- With *Grand Battle! 3*: **Hina** as a playable character, the stages **Jaya** and **Skypiea**, and more of Ace and Smoker
- **Switch everything on or off:** every character, stage, costume and option, for the PC and for disc images alike. **Vanilla** plays the original game
- **Stage items:** the Items row in the Versus and Tournament rules has On, Coins Only, No Buffs and Off. Page numbers show which stages you are looking at

## What you need

- 64-bit Windows 10 or 11, and about 15 GB of free space while installing
- Your own disc images:

| Disc | Adds |
|---|---|
| *One Piece: Grand Adventure* (USA) | the original game; always needed |
| *One Piece: Grand Battle! Rush* (Japan) | Grand Adventure+ |
| *One Piece: Grand Battle! 3* (Japan), with Rush | Hina, Jaya, Skypiea and more |
| *One Piece: Grand Battle* (USA) | one more opening movie |

## How to use

1. Download `Grand_Adventure_Plus.zip` and unzip it into a folder with a plain name. Windows may warn about the program because it isn't code-signed.
2. Run `Grand Adventure+.exe`. On the **Discs** tab, choose your discs and press **Install**. If you only want a disc image, choose **ISOs only** there; it is quicker.
3. On the **Play/Build** tab, switch characters, stages, costumes and options on or off and choose voices and the rest. A bar shows how much of a console's memory your choice takes. Then press **Play**, or **Build ISO** for Dolphin, a GameCube or a Wii. A cover picture, `GOXEAF.png`, is saved beside the image.

**Updating?** Unzip over your old folder, start the program and accept the update. It needs your Rush disc image again, and your Grand Battle! 3 one if you have it. Saves and settings stay.

**Coming from GA+ Recomp?** Unzip the new folder beside your old `GA+ Recomp` folder. The program then offers to move your games and saves over.

**Mods (PC only):** the Play/Build tab also lists the mods in the `mods` folder, three to begin with. You can switch them while playing. A mod is a folder with a `mod.json` and a `mod.c`; copy one of ours to start your own. Mods are programs: only use ones you trust.

**Install cache** keeps up to 256 MiB of reusable parts and voice conversions on this PC for updates. Use **Discs → Clear install cache** to remove them. Set `GA_INSTALL_CACHE=0` before launching to use temporary storage for that session.

**Saves:** a save with everything unlocked, **Complete**, is on the **Saves** tab once the game is installed. The tab also imports saves from Dolphin. **Convert...** turns a save of the original game into one for Grand Adventure+ on a console or emulator.

**Controllers:** On Windows, open **Controller** and click **Press to assign** beside a player. Press a button on that player's pad. Select the player's buttons and click a binding to change it. Moonlight may present a DualSense as a DualShock 4 or Xbox pad. The live display shows which player receives your input. **Rumble** works on Xbox, PlayStation and GameCube pads; also turn on 1P / 2P Rumble Feature in the game's Options, which are part of your save.

If something goes wrong, [report it](https://github.com/SGTgopher/Grand-Adventure-Plus/issues) and attach the newest file from the `crash_logs` folder, if there is one. A Mac version is experimental.

Please don't share disc images you build, or the program's folder after installing: they hold game data from your discs.

## License

The program code is free software under the [GNU General Public License, version 3](LICENSE), without any warranty. Copyright (C) 2026 SGTgopher. The artwork, icons, textures, the mod's own game content and anything made from your discs are not covered by it. Parts by others are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

Building it yourself needs Python 3, PyInstaller and MinGW-w64 GCC: run `patcher/build_exe.bat` and `launcher/build_exe.py`.

Unofficial fan project, not affiliated with or endorsed by Bandai Namco, Shueisha, Toei Animation or Nintendo. One Piece and all related characters, names, music and artwork belong to their owners.

## Credits

SGT gopher. Luffy's 7th costume and the Anime Colors textures by Remote_Performer2021 ([release post](https://www.reddit.com/r/OnePiece/comments/1jkc79t/one_piece_grand_adventure_texture_color_mod/)).
