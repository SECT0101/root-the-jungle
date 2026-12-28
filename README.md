# Root the Jungle – a side-view jungle game for the [WiFi Pineapple Pager](https://hak5.org/products/wifi-pineapple-pager)

<p align="center"><img src="docs/logo.png" width="300" alt="Root the Jungle logo"></p>

[![Buy Me a Coffee](https://img.shields.io/badge/Buy_me_a_coffee-support-FFDD00?logo=buymeacoffee&logoColor=black)](https://www.buymeacoffee.com/sect0101)

<p align="center"><img src="docs/hero.gif" width="720" alt="Root the Jungle in motion: the title, a vine over a tar pit, logs on the river, the big gator, the stone guardian, and the run from the volcano"></p>

Play **Tac-Pine**, find five treasures in each level and reach the temple gate before four minutes are up. Swing over tar pits, ride logs across the river, free **NUTZ** and get out before the volcano erupts. An original game with its own levels, art and sounds. It never touches a radio.

> **Version 1.0.0.** Three levels, two boss fights and an ending. All three levels were played on a real Pager before release.

**Written in DuckyScript™ + Bash (and Python standard library) for the WiFi Pineapple Pager. A community payload, not supported or guaranteed by Hak5.** The layout follows the official [hak5/wifipineapplepager-payloads](https://github.com/hak5/wifipineapplepager-payloads) library, so the payload folder can be copied straight to the Pager.

## Payloads

| Payload | Category | Description |
|---|---|---|
| [RootTheJungle](library/user/games/RootTheJungle) | user / games | Side-view running and jumping game: vines, gators, tunnels, lava, a stone guardian and 15 treasures |

## In action

| | |
|:---:|:---:|
| ![Tac-Pine jumps onto a vine, swings over the tar pit and picks up the ruby](docs/vine.gif)<br>Swing over the tar pit | ![Tac-Pine crosses the river on two floating logs while a piranha jumps](docs/river.gif)<br>Ride the logs, mind the piranha |
| ![The big gator charges, Tac-Pine jumps over it and lands on it while it is dizzy](docs/big-gator.gif)<br>Jump the big gator | ![The stone guardian is lured onto a cracked slab, smashes it and falls through](docs/guardian.gif)<br>Lure the stone guardian onto a cracked slab |

Recorded on a PC straight from the game, at the game's own speed and ten pictures a second. The test player from `tools` has the buttons.

## Screenshots

Straight from the game, at twice the Pager's 480x222 screen size.

<p align="center"><img src="docs/title.png" width="98%" alt="Root the Jungle title screen with Tac-Pine on a vine"></p>
<p align="center"><img src="docs/vine.png" width="49%" alt="Level 1, The Jungle: swinging over a tar pit"> <img src="docs/gators.png" width="49%" alt="Level 1: standing on a gator"></p>
<p align="center"><img src="docs/river.png" width="49%" alt="Level 2, River and Ruins: riding a log while a piranha jumps"> <img src="docs/big-gator.png" width="49%" alt="Level 2: the big gator charges"></p>
<p align="center"><img src="docs/volcano.png" width="49%" alt="Level 3, Volcano and Temple: stepping stones in the lava"> <img src="docs/dark-room.png" width="49%" alt="Level 3: the dark room with one torch lit"></p>
<p align="center"><img src="docs/guardian.png" width="49%" alt="Level 3: the stone guardian raises its fists"> <img src="docs/ending.png" width="49%" alt="The ending: the volcano wakes up"></p>

## Quick start

1. Copy the `RootTheJungle` folder to `/root/payloads/user/games/` on the Pager.
2. Run **Root the Jungle** from the payload menu.

Controls, tips and how to beat each level: [library/user/games/RootTheJungle/README.md](library/user/games/RootTheJungle/README.md).

## Play on a PC

On Windows with Python 3, run `python play_pc.py` (or double-click `play_pc.bat`). Arrow keys or WASD run and climb, Space jumps, X pauses, + and - resize.

## Repository layout

```
library/
└── user/
    └── games/
        └── RootTheJungle/
            ├── payload.sh          # the payload: checks, screen takeover, launch
            ├── README.md           # full usage
            └── game/
                ├── play_pager.py   # Pager screen, buttons, buzzer and vibration
                ├── game.py         # the pictures and the menus
                ├── world.py        # the rules: running, jumping, dangers and bosses
                ├── level.py        # the levels, as editable text
                ├── art.py          # backgrounds and pixel art, as editable text
                ├── sounds.py       # sound effects and jingles
                └── gfx.py, font.py # drawing in the Pager's screen format
play_pc.py, play_pc.bat     # Windows version
tools/
├── make_pager_zip.py       # builds the ready-to-copy zip
├── test_game.py            # a bot that proves every level can be finished
├── test_pager.py           # runs the Pager version with stand-in hardware
└── test_launcher.sh        # runs payload.sh with stand-in Pager commands
```

## Legal

WiFi Pineapple and DuckyScript are trademarks of Hak5 LLC. This project is not affiliated with or endorsed by Hak5. The 5x7 bitmap font is from pagerctl by brAinphreAk ([MIT License](library/user/games/RootTheJungle/THIRD-PARTY-LICENSES.txt)).

## License

[GPL-3.0](LICENSE)
