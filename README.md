# .dotfiles

Personal Linux shell configuration and utilities, with optional GNU Stow
packages for Bash, Zed, and Sublime Text.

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

## Setup

`bash/` contains the shell files and scripts, `zed/` disables Zed's client-side
telemetry, and `sublime/` retains the previous Sublime Text settings. Stow
creates links without copying the files, so edits to a linked file also change
this checkout. For example, `bash/.bashrc` is linked to `~/.bashrc`.

Preview the Bash links first, then apply them:

```sh
stow -n -v -d "$HOME/.dotfiles" -t "$HOME" bash
stow -d "$HOME/.dotfiles" -t "$HOME" bash
```

Replace `bash` with `zed` or `sublime` to install that package separately; use
`--no-folding` with `zed` to keep its other settings outside the checkout.
Stow refuses to overwrite conflicting files: compare and back up any existing
settings before deciding what to do. Do not use `--adopt` unless you intend to
move those files into the repository. Disabling Zed's client-side telemetry
does not disable server-side data associated with optional hosted services.

Stow is optional: manually created symlinks work too, but require maintaining
each link individually.

---

### Syncing

Run `sh ~/.dotfiles/.bin/sync-dotfiles.sh` from any directory to fast-forward
`master` from `origin` and stow the `bash` package into `$HOME`. Pass package
names such as `bash zed` to include additional settings. The helper refuses to
run if the checkout contains staged, modified, untracked, or ignored files; it
never stashes or removes them. Resolve or move those files before syncing.
Use `sh ~/.dotfiles/.bin/sync-dotfiles.sh --no-stow` to pull without Stow or
changing links. Existing symlinks pick up updated files automatically, but
new dotfiles need links created separately.

---

## Utilities

The [Docker-to-LXC exporter](https://gist.github.com/umer936/0173a5be42fdea2db3490ae4b70a82f9)
is maintained as a public gist.

Run `~/.dotfiles/clean_files.sh` in a terminal to preview text files in the
current directory and choose whether to delete each one. It skips hidden files,
directories, and symlinks.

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
