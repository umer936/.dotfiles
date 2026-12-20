# .dotfiles

This repo contains my personal configuration files (.dotfiles) for Linux. I use [GNU Stow](https://www.gnu.org/software/stow/) to manage them by creating symbolic links to the correct locations.

Example:
`~/.dotfiles/bash/.bashrc` → `~/.bashrc`

---

## Install Stow

```sh
# Debian/Ubuntu
sudo apt install stow

# macOS
brew install stow

# Fedora
sudo dnf install stow
```

If no package manager, download manually:

```sh
wget http://ftp.gnu.org/gnu/stow/stow-latest.tar.gz
```

> ⚠️ Windows not supported (should I?). [See this PowerShell port](https://github.com/mattialancellotti/Stow/blob/master/Main.ps1)

---

## Usage

### 1. Move files into your dotfiles repo

```sh
mkdir -p ~/.dotfiles/path/to/file/
mv ~/path/to/file ~/.dotfiles/path/to/file/
```

### 2. Create the symlinks

```sh
stow -d ~/.dotfiles -t ~ path/to/file/
```

* `-d`: directory with dotfiles
* `-t`: target directory (usually `~`)
* `path/to/file/`: the folder inside your dotfiles repo to link

---

## Display controls

Run `.bin/display.sh` directly from the repository:

```sh
~/.dotfiles/.bin/display.sh gnome get
~/.dotfiles/.bin/display.sh gnome set 42
~/.dotfiles/.bin/display.sh backlight intel_backlight get
sudo ~/.dotfiles/.bin/display.sh backlight intel_backlight set 42
sudo ~/.dotfiles/.bin/display.sh backlight intel_backlight on
sudo ~/.dotfiles/.bin/display.sh backlight intel_backlight off
~/.dotfiles/.bin/display.sh xrandr eDP-1 0.7
~/.dotfiles/.bin/display.sh dpms off
```

GNOME commands use the session D-Bus brightness property; availability depends
on the GNOME session and hardware. Backlight device names are listed under
`/sys/class/backlight/`. Backlight brightness uses raw values up to the device's
`max_brightness`, not percentages; writing typically requires root or a
configured permission rule. Turning the backlight on does not change brightness,
so restore a nonzero value if needed. `off` requests power-down (`bl_power=4`);
driver support varies. Setting brightness to zero or dimming to zero can make
the screen unreadable.

The `xrandr` command changes software brightness, not the physical backlight.
It and `dpms` require an X11 session; use `xrandr` to find the exact output name.
DPMS turns displays off temporarily, and input generally wakes them.

---

## References

* https://www.gnu.org/software/stow/
* https://www.gnu.org/software/stow/manual/stow.html
* https://systemcrafters.net/managing-your-dotfiles/using-gnu-stow/
