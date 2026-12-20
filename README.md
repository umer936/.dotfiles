# .dotfiles

Personal Linux shell configuration and utilities, with packages for Bash and
Zed.

---

## Setup

`bash/` contains the shell files and scripts, and `zed/` disables Zed's
client-side telemetry. Install the Bash links with:

```sh
sh "$HOME/.dotfiles/.bin/link-dotfiles.sh" bash
```

Use `zed` to install that package separately, or `bash zed` for both. The
helper checks for conflicts before creating links and never overwrites existing
files. Compare and back up conflicting settings before deciding what to do.
Existing correct links, including directory links created by Stow, are kept.
New links point to individual files, so other settings stay outside the
checkout. Changes through a link also change this checkout.

Disabling Zed's client-side telemetry does not disable server-side data
associated with optional hosted services.

---

### Syncing

Run `sh ~/.dotfiles/.bin/sync-dotfiles.sh` from any directory to fast-forward
`master` from `origin` and link the `bash` package into `$HOME`. Pass package
names such as `bash zed` to include additional settings. The helper refuses to
run if the checkout contains staged, modified, untracked, or ignored files; it
never stashes or removes them. Resolve or move those files before syncing.
Use `sh ~/.dotfiles/.bin/sync-dotfiles.sh --pull-only` (formerly `--no-stow`) to
pull without changing links. The sync helper checks for link conflicts after
pulling; on a conflict, the checkout may already have advanced, but existing
home files are untouched.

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
