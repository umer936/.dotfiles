#!/bin/bash

if [[ ! -t 0 ]]; then
    echo "Run this script in an interactive terminal." >&2
    exit 1
fi

if ! command -v file >/dev/null 2>&1; then
    echo "The file command is required." >&2
    exit 1
fi

status=0

delete_file() {
    if [[ -L "$1" || ! -f "$1" ]]; then
        printf 'File is no longer a regular file: %s\n' "$1" >&2
        return 1
    fi
    if rm -- "$1"; then
        echo "Deleted."
    else
        printf 'Could not delete: %s\n' "$1" >&2
        return 1
    fi
}

for file in *; do
    [[ -f "$file" && ! -L "$file" ]] || continue

    if ! mime=$(file --mime-type -b -- "$file"); then
        printf 'Could not identify: %s\n' "$file" >&2
        status=1
        continue
    fi

    if [[ "$mime" == text/* || "$mime" == application/json || "$mime" == application/xml || "$mime" == application/javascript ]]; then

        echo
        echo "=================================================="
        echo "FILE: $file"
        echo "TYPE: $mime"
        echo "=================================================="

        # Display file contents
        if ! {
            if command -v batcat >/dev/null 2>&1; then
                batcat --style=plain --color=never --paging=never --line-range=:100 -- "$file"
            elif command -v bat >/dev/null 2>&1; then
                bat --style=plain --color=never --paging=never --line-range=:100 -- "$file"
            else
                head -n 100 -- "$file"
            fi
        }; then
            printf 'Could not preview: %s\n' "$file" >&2
            status=1
            continue
        fi

        echo
        echo "=================================================="
        if ! read -r -p "[D]elete / [K]eep / [Q]uit / [M]ore: " choice; then
            echo "Input ended; no further files will be deleted." >&2
            exit 1
        fi

        case "$choice" in
            d|D)
                delete_file "$file" || status=1
                ;;
            k|K)
                echo "Kept."
                ;;
            m|M)
                if ! less -- "$file"; then
                    printf 'Could not show file: %s\n' "$file" >&2
                    status=1
                    continue
                fi
                if ! read -r -p "Delete this file? (y/N): " confirm; then
                    echo "Input ended; no further files will be deleted." >&2
                    exit 1
                fi
                if [[ "$confirm" == "y" || "$confirm" == "Y" ]]; then
                    delete_file "$file" || status=1
                fi
                ;;
            q|Q)
                echo "Quitting."
                exit "$status"
                ;;
            *)
                echo "Keeping file."
                ;;
        esac
    fi
done

echo
echo "Finished!"
exit "$status"
