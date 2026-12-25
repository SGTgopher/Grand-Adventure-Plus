# One Piece: Grand Adventure+

A fan mod of *One Piece: Grand Adventure* (GameCube, USA) that brings in content from the Japanese-only *One Piece: Grand Battle! Rush*, with an optional edition that also uses *One Piece: Grand Battle! 3*.

**[Download the latest release](https://github.com/SGTgopher/Grand-Adventure-Plus/releases/latest)**

This project contains **no game data**. The download is a patcher: `GA_Patcher.exe` builds the modded disc image from your own copies of the games.

## What's in the mod

- **Aokiji and Foxy** as playable characters: moves, super and ultimate attacks, voices, select-screen art, health-bar icons, English command lists, and their supports (Aokiji's bicycle, Foxy's Hamburg and Porche). Foxy's Noro Noro Beam traps the opponent with a countdown, his Counter Foxy Blow leaves a biting fox head and his Foxy Ducking slows boxes and chests, as in Grand Battle! Rush
- **Mary Geoise and Foxy's ship**, the Japanese-exclusive stages, with the English game's items and stage hazards
- **Japanese-exclusive costumes** as costume 5 for Luffy (Afro Luffy), Usopp, Sanji, Nami, Chopper and Robin, with their Japanese taunts and Afro Luffy's Japanese ultimate attack
- **Costume 6** for the same six: Grand Adventure's original costume 5, on a scrolling costume list (character select and the Grand Adventure crew screen)
- **Costume 7 for Luffy**, contributed by [Remote_Performer2021](https://www.reddit.com/r/OnePiece/comments/1jkc79t/one_piece_grand_adventure_texture_color_mod/): a yellow vest and red shorts, with its own portraits
- **Japanese voices** for the shared characters, each line tied to the same move or event as in the Japanese game, at English-game volume, and Japanese stand-ins for lines only the English game has (Tashigi, Zeff, Kuina, Vivi and Wapol stay English), with English voices as an option (Aokiji and Foxy always speak Japanese)
- A choice of opening movie: Grand Battle Rush, the English Grand Battle's, Grand Adventure's original, or none
- Smoker's and Mihawk's Japanese battle models, and Smoker's cigars on his portraits and icons
- **Textures** choice: the game's own colours, or **Anime Colors**, the [colour corrections by Remote_Performer2021](https://www.reddit.com/r/OnePiece/comments/1jkc79t/one_piece_grand_adventure_texture_color_mod/)
- **Original names** instead of the 4Kids names (Zoro, Smoker, Ace and others) in the menus, Treasure and Grand Adventure
- Storeroom and Groggy Ring on stage select, with their fixed cameras, and a second stage-select page with the Grand Adventure stages
- Stage select in Training
- A widescreen option (Off / 3D / 3D+2D)
- Its own game ID (GOXEAF), so it keeps its own save file (the patcher's **Convert Save** tab carries over a stock Grand Adventure save), and its own "+" title logo and disc banner, both showing the version

### Saving Ace edition (0.169.1, optional)

With your own *One Piece: Grand Battle! 3* (Japan) disc, the patcher can also add Smoker's official Grand Battle! 3 cigar art on his portraits and icons, Ace's ASCE tattoo on his portraits and battle model, and Japanese voices for Ace and Ohm, and more Japanese stand-ins from Grand Battle! 3. In the patcher's **Saving Ace Expansion [BETA]** tab you can build this edition from all three discs, or upgrade a 0.169.0 ISO made by the patcher.

## What you need

- Windows 10/11, 64-bit (Python not needed)
- Your own unmodified ISO of *One Piece: Grand Adventure* (USA, GOQEAF)
- Your own ISO of *One Piece: Grand Battle! Rush* (Japan, GOPJB2); NKit is fine
- Optional, for 0.169.1: your own *One Piece: Grand Battle! 3* (Japan, GOGJB2) as a plain full ISO
- Optional, for the Grand Battle intro: your own *One Piece: Grand Battle* (USA, GOPEB2); NKit is fine
- About 7 GB of free disk space; the build takes about 3-10 minutes

## How to use

1. Download `GA_Plus_0.167.0_patcher.zip` from the [latest release](https://github.com/SGTgopher/Grand-Adventure-Plus/releases/latest) and unzip it.
2. Run `GA_Patcher.exe` and pick a tab: **Build 0.169.0**, or **Saving Ace Expansion [BETA]** (0.169.1) with **Build from scratch** or **Upgrade existing 0.169.0 ISO**. Choose the discs it asks for, Japanese or English voices, the intro movie, the textures, and where to save the new ISO.
3. Press **Build patched ISO** and leave the window open until it finishes.
4. Play the new ISO in Dolphin, on a GameCube with GC Loader and Swiss, or on a Wii with Nintendont.

The patcher checks every disc and stops if one isn't the expected version. It writes `ga_patch_log.txt` next to the new ISO; please include it when reporting a problem. Windows may warn about the exe because it isn't code-signed; the patcher's source code is attached to each release.

## Legal

Unofficial fan project, not affiliated with or endorsed by Bandai Namco, Shueisha or Toei Animation. One Piece and all related characters, names, music and artwork belong to their owners. No game data is distributed; you need your own copies of the games. Please don't share patched ISOs.

## Credits

SGT gopher

[Luffy's costume 7 and the Anime Colors textures](https://www.reddit.com/r/OnePiece/comments/1jkc79t/one_piece_grand_adventure_texture_color_mod/) by Remote_Performer2021
