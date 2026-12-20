#!/bin/sh

set -eu

: "${HOME:?HOME must be set}"

if [ "$#" -eq 0 ]; then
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
repo=$(dirname "$(dirname "$script_path")")

link_tree() (
    source_dir=$1
    target_dir=$2
    phase=$3

    for source in "$source_dir"/.[!.]* "$source_dir"/..?* "$source_dir"/*; do
        [ -e "$source" ] || [ -L "$source" ] || continue
        target=$target_dir/${source##*/}

        if [ -L "$target" ]; then
            if resolved=$(readlink -f "$target") &&
                [ "$resolved" = "$(readlink -f "$source")" ]; then
                continue
            fi
            printf 'Conflicting symlink: %s\n' "$target" >&2
            exit 1
        fi

        if [ -d "$source" ] && [ ! -L "$source" ]; then
            if [ -e "$target" ] && [ ! -d "$target" ]; then
                printf 'Expected a directory: %s\n' "$target" >&2
                exit 1
            fi
            if [ "$phase" = link ] && [ ! -d "$target" ]; then
                mkdir "$target"
            fi
            link_tree "$source" "$target" "$phase"
        elif [ -e "$target" ]; then
            printf 'Conflicting file: %s\n' "$target" >&2
            exit 1
        elif [ "$phase" = link ]; then
            ln -sT "$source" "$target"
        fi
    done
)

for package do
    if [ ! -d "$repo/$package" ]; then
        printf 'Package directory not found: %s\n' "$repo/$package" >&2
        exit 1
    fi
done

for phase in check link; do
    for package do
        link_tree "$repo/$package" "$HOME" "$phase"
    done
done
