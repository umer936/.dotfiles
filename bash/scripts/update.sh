#!/bin/sh

set -eu

if [ ! -r /etc/os-release ]; then
    printf '%s\n' 'Cannot determine the operating system: /etc/os-release is unreadable.' >&2
    exit 1
fi

os_id=
os_like=
while IFS='=' read -r key value; do
    case "$key" in
        ID|ID_LIKE)
            value=${value#\"}
            value=${value%\"}
            value=${value#\'}
            value=${value%\'}
            case "$key" in
                ID) os_id=$value ;;
                ID_LIKE) os_like=$value ;;
            esac
            ;;
    esac
done < /etc/os-release

manager=
case "$os_id" in
    debian|ubuntu) manager=apt ;;
    fedora|rhel|centos) manager=dnf ;;
esac

if [ -z "$manager" ]; then
    case " $os_like " in
        *' debian '*|*' ubuntu '*) manager=apt ;;
        *' fedora '*|*' rhel '*|*' centos '*) manager=dnf ;;
    esac
fi

if [ -z "$manager" ]; then
    if command -v apt-get >/dev/null 2>&1 && ! command -v dnf >/dev/null 2>&1; then
        manager=apt
    elif command -v dnf >/dev/null 2>&1 && ! command -v apt-get >/dev/null 2>&1; then
        manager=dnf
    else
        printf '%s\n' 'Cannot choose between apt and dnf for this operating system.' >&2
        exit 1
    fi
fi

run_step() {
    step=$1
    shift
    printf '\n%s\n' "$step"
    if "$@"; then
        return 0
    else
        status=$?
        printf 'Failed: %s (exit %s)\n' "$step" "$status" >&2
        return "$status"
    fi
}

if ! command -v sudo >/dev/null 2>&1; then
    printf '%s\n' 'Cannot update system packages: sudo is unavailable.' >&2
    exit 1
fi

case "$manager" in
    apt)
        if ! command -v apt-get >/dev/null 2>&1; then
            printf '%s\n' 'Cannot update system packages: apt-get is unavailable.' >&2
            exit 1
        fi
        run_step 'Refreshing apt package lists' sudo apt-get update
        run_step 'Upgrading apt packages' sudo apt-get dist-upgrade
        ;;
    dnf)
        if ! command -v dnf >/dev/null 2>&1; then
            printf '%s\n' 'Cannot update system packages: dnf is unavailable.' >&2
            exit 1
        fi
        run_step 'Upgrading dnf packages' sudo dnf upgrade --refresh
        ;;
esac

if command -v rustup >/dev/null 2>&1; then
    run_step 'Updating the stable Rust toolchain' rustup update stable
else
    printf '\n%s\n' 'Skipping Rust toolchain: rustup is unavailable.'
fi

if command -v cargo >/dev/null 2>&1 && command -v cargo-install-update >/dev/null 2>&1; then
    run_step 'Updating installed Cargo packages' cargo install-update -ag
else
    printf '\n%s\n' 'Skipping Cargo packages: cargo or cargo-install-update is unavailable.'
fi

if [ "$manager" = apt ] && command -v dpkg-query >/dev/null 2>&1; then
    if discord_status=$(dpkg-query -W -f='${db:Status-Status}' discord 2>/dev/null); then
        if [ "$discord_status" = installed ]; then
            for dependency in curl dpkg; do
                if ! command -v "$dependency" >/dev/null 2>&1; then
                    printf 'Cannot update the Discord Debian package: %s is unavailable.\n' "$dependency" >&2
                    exit 1
                fi
            done
            script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
            run_step 'Updating the Discord Debian package' bash "$script_dir/discordUpdate.sh"
        else
            printf '\n%s\n' 'Skipping Discord Debian package: not installed.'
        fi
    else
        status=$?
        if [ "$status" -ne 1 ]; then
            printf 'Failed to inspect the Discord Debian package (exit %s).\n' "$status" >&2
            exit "$status"
        fi
        printf '\n%s\n' 'Skipping Discord Debian package: not installed.'
    fi
elif [ "$manager" = apt ]; then
    printf '\n%s\n' 'Skipping Discord Debian package: dpkg-query is unavailable.'
else
    printf '\n%s\n' 'Discord RPM updates, if installed, are handled by dnf.'
fi

if command -v flatpak >/dev/null 2>&1; then
    if flatpaks=$(flatpak list --app --columns=application); then
        case "
$flatpaks
" in
            *'
com.discordapp.Discord
'*) run_step 'Updating the Discord Flatpak' flatpak update com.discordapp.Discord ;;
            *) printf '\n%s\n' 'Skipping Discord Flatpak: not installed.' ;;
        esac
    else
        status=$?
        printf 'Failed to inspect installed Flatpak applications (exit %s).\n' "$status" >&2
        exit "$status"
    fi
else
    printf '\n%s\n' 'Skipping Discord Flatpak: flatpak is unavailable.'
fi
