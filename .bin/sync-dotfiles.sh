#!/bin/sh

set -eu

link_files=true
if [ "${1-}" = --pull-only ]; then
    shift
    if [ "$#" -ne 0 ]; then
        printf '%s\n' '--pull-only cannot be combined with package names.' >&2
        exit 2
    fi
    link_files=false
elif [ "$#" -eq 0 ]; then
    set -- bash
fi

for package do
    case "$package" in
        bash|zed) ;;
        *)
            printf 'Unknown package: %s (choose bash or zed)\n' "$package" >&2
            exit 2
            ;;
    esac
done

script_path=$(readlink -f "$0")
script_dir=$(dirname "$script_path")
cd "$script_dir/.."

if [ "$(git symbolic-ref --quiet --short HEAD)" != master ]; then
    printf '%s\n' 'Sync requires the master branch.' >&2
    exit 1
fi

check_clean() {
    status=$(git status --porcelain --untracked-files=all --ignored)
    if [ -n "$status" ]; then
        printf '%s\n' 'Sync requires a clean checkout, including untracked and ignored files:' "$status" >&2
        exit 1
    fi
}

check_clean
git pull --ff-only origin master
check_clean
if [ "$link_files" = true ]; then
    sh "$script_dir/link-dotfiles.sh" "$@"
fi
