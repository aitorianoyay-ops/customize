# customize

Customize your Linux desktop step by step, from the terminal. You choose; it writes the configuration, checks it, reloads it, and can always undo it.

![customize in action](media/demo.gif)

It is a single Python file with no dependencies.

## What it can change

- **14 ready-made styles** and 24 color palettes, plus one taken from any photo and a “Surprise me” button that invents a new one
- **Wallpapers**: drawn by the program, your own photos (with filters) or videos
- **Windows, blur and animations**: windows that burn, shatter or swirl, where the desktop supports it
- **Widgets**: clock, weather, music, system monitor, visualizer… and a creator to build your own piece by piece, or in QML
- **Shortcuts, icons, cursor, fonts, terminal and prompt**
- **The whole terminal**, with [MyTerminal](#myterminal)
- **A free zone** for your own configuration code and commands

| | |
|---|---|
| ![Styles](media/styles.jpg) | ![Widget creator](media/creator.jpg) |
| ![Widgets](media/widgets.jpg) | ![Neon](media/neon.jpg) |
| ![Paper](media/paper.jpg) | ![Deep Sea](media/deep-sea.jpg) |

## Install

You need Python 3.11 or later. From this folder:

```sh
install -Dm755 customize ~/.local/bin/customize
customize
```

If the command is not found, add `~/.local/bin` to your `PATH`.

Optional programs, used if they are there: `quickshell` (widgets on Wayland), `conky` (widgets on the other desktops), `imagemagick` and `rsvg-convert` (photos, filters and sharper wallpapers), `cava`, `playerctl`, `mpvpaper`, `picom`, `starship`. The last step tells you which ones are missing for what you chose.

## Use

```
customize                        open the program
customize --surprise             invent a complete style and apply it
customize --wallpaper [IMAGE]    change only the wallpaper
customize --profile NAME         apply a saved profile
customize --widgets on|off|move|toggle
customize --preview              show what would change, without touching anything
customize --undo                 undo the last time you applied
customize --restore              undo everything this program has done
```

In the program: arrows and Enter to choose, Tab for the next step, `a` to apply, `z` to undo a choice, `?` for help. The mouse works too.

## MyTerminal

```sh
customize --MT
```

A program of its own, inside customize, just for the terminal.

![MyTerminal](media/myterminal.jpg)

- **14 styles** and a “Surprise me” button
- **Colors** (the 16 of them, one by one if you like), **font, window, tabs, cursor** and a **picture behind the text**
- **A prompt made piece by piece**: folder, git, language, battery, time, your own text… in nine shapes. It uses `starship`
- **A welcome** when a terminal opens: your name in huge letters, pixel art, your own picture or ASCII art, system information, a reminder, a random phrase
- **Commands** (`mkcd`, `extract`, better lists, your own) **and keys** for splits and tabs
- **A free zone** with files of your own that are read last

```
customize --MT --style NAME      apply a ready-made style
customize --MT --surprise        invent a terminal and apply it
customize --MT --profile NAME    apply a saved profile
customize --MT --preview         show what would change
customize --MT --off             turn it off
```

The prompt, the welcome and the commands work in bash, zsh and fish. The rest depends on your terminal:

| Terminal | State |
|---|---|
| kitty | Tested in live sessions with bash and fish |
| ghostty, foot, Alacritty, Konsole, GNOME Terminal | Written from their documentation, not tried on a real installation yet |

Each desktop keeps its own terminal, and what you set here wins over the terminal step of customize.

## Desktops

| Desktop | State |
|---|---|
| niri | Used on a real desktop and tested in live sessions |
| Hyprland, KDE Plasma, Sway, driftwm, i3 | Configuration and undo tested; less tested in real use |
| GNOME, XFCE, Cinnamon, MATE | Undo tested, but part of their settings has not been tried on a real installation yet |

Not every desktop can do everything: the program hides or explains what yours does not support.

## Safety

- The previous value of everything it changes is saved in `~/.config/customize/history`. `--undo` goes back one step and `--restore` goes back to the start. If something cannot be undone, its backup is kept.
- In your own files it only adds a marked block (`>>> customize >>>`) or changes single settings. The rest stays as it was.
- Codes pasted from other people only bring looks: any command, shortcut, file path or QML inside them is discarded.
- It only uses the network for the weather widget (open-meteo.com, or wttr.in with conky) and for the `weather` command of MyTerminal, if you turn it on (wttr.in).

## Tests

```sh
python3 tests/test_customize.py
```

They run in a throwaway home folder and do not touch your desktop.

Names and comments inside the code are in Spanish; everything the program shows is in English.

## License

[MIT](LICENSE)
