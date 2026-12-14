# aurora-grub

A dark GRUB theme with a violet and cyan glow, a centred menu card and a countdown bar.

![The aurora-grub boot menu](preview.png)

*Real GRUB menu, captured in a virtual machine.*

## Features

- Fits any screen shape, in four sizes: 720p, 1080p, 1440p and 4K
- Works with Secure Boot on
- Logos for 30+ systems, including Fedora, Ubuntu, Debian, Arch, openSUSE, Windows and macOS
- An installer that detects your distro, screen and Secure Boot
- Puts your settings back if an install fails, and uninstalls cleanly

## Install

Download or clone this repository, then run this from its folder:

```bash
./install.sh --check    # optional: show what was detected, change nothing
sudo ./install.sh
```

Reboot to see the theme.

| Option | What it does |
|---|---|
| `--size 720p` | Use a certain size: `720p`, `1080p`, `1440p` or `2160p` |
| `--show-menu` | Always show the boot menu. Some distros, such as Ubuntu, hide it |
| `--detect-os` | Look for other systems, such as Windows. Needs `os-prober` |
| `--uninstall` | Remove the theme and undo its settings |

The installer copies the theme into GRUB's `themes` folder, adds a marked block to `/etc/default/grub` and regenerates `grub.cfg`. Your original settings are saved as `/etc/default/grub.bak-before-aurora-grub`.

## Secure Boot

With Secure Boot on, GRUB refuses to load font files from disk. The installer detects this and uses GRUB's built-in font instead, so the menu text looks plainer. On 1440p and 4K screens it also uses a lower resolution, because that font has only one small size.

![The menu with Secure Boot on](preview-secure-boot.png)

If you turn Secure Boot on or off later, run the installer again.

## Supported systems

You need GRUB 2 with a graphical menu, on UEFI or BIOS.

The installer is tested in containers on Ubuntu, Debian, Linux Mint, Kali, Arch, Manjaro, openSUSE Tumbleweed, Fedora, Rocky Linux 9, AlmaLinux 8, Mageia, Void, Alpine and Gentoo. The menu itself is tested in a virtual machine using Fedora's GRUB. Other distros that use GRUB 2 are likely to work.

- **NixOS:** set `boot.loader.grub.theme` to one of the folders in `aurora-grub/` instead of using the installer.
- **openSUSE MicroOS and similar:** run the installer inside `transactional-update shell`. This is untested.
- **Not supported:** systemd-boot, rEFInd, Limine, GRUB Legacy, and text-only or serial consoles.

## Customise

Colours, layout, text and icons are all in `build.py`, and the fonts it needs are listed at the top. After editing, run:

```bash
python3 build.py
sudo ./install.sh
```

To preview without rebooting, with [podman](https://podman.io) installed:

```bash
tests/boot.sh aurora-grub/1080p 1920x1080 shot.png
```

`tests/install.sh` runs the installer tests.

## Licence and credits

The code and artwork are under the [MIT licence](LICENSE). These parts have their own terms:

- [Inter](https://github.com/rsms/inter) and [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), converted to GRUB's font format: SIL Open Font License 1.1, in [`LICENSES`](LICENSES)
- Linux, BSD and macOS logo shapes from [Font Logos](https://github.com/lukas-w/font-logos), and Windows logo shapes from [Devicon](https://github.com/devicons/devicon) (MIT, in [`LICENSES`](LICENSES)), both by way of [Nerd Fonts](https://github.com/ryanoasis/nerd-fonts)

Logos and product names are trademarks of their owners. This project is not affiliated with or endorsed by them.
