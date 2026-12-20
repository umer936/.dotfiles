#!/bin/bash

set -euo pipefail

if (( $# > 1 )); then
    printf 'Usage: %s [repository-subdirectory]\n' "$0" >&2
    exit 1
fi

target_dir=${1:-.}
repo_root=$(realpath -e -- "$(git rev-parse --show-toplevel)")
target_path=$(realpath -e -- "$repo_root/$target_dir")

if [[ ! -d "$target_path" || ( "$target_path" != "$repo_root" && "$target_path" != "$repo_root/"* ) ]]; then
    printf 'Error: target directory must be inside the repository: %s\n' "$target_dir" >&2
    exit 1
fi

current_branch=$(git symbolic-ref --quiet --short HEAD) || {
    echo 'Error: a branch must be checked out.' >&2
    exit 1
}
remote_ref="origin/$current_branch"
git fetch origin "$current_branch"

if [[ "$target_path" == "$repo_root" ]]; then
    target_relative=.
else
    target_relative=${target_path#"$repo_root"/}
fi

git -C "$repo_root" --literal-pathspecs ls-tree -r -z "$remote_ref" -- "$target_relative" |
while IFS= read -r -d '' entry; do
    metadata=${entry%%$'\t'*}
    remote_mode=${metadata%% *}
    file=${entry#*$'\t'}
    full_path="$repo_root/$file"

    [[ "$remote_mode" == 100644 || "$remote_mode" == 100755 ]] || continue
    git -C "$repo_root" --literal-pathspecs ls-files --error-unmatch -- "$file" >/dev/null 2>&1 || continue
    [[ -z $(git -C "$repo_root" --literal-pathspecs ls-files --unmerged -- "$file") ]] || continue
    [[ -f "$full_path" && ! -L "$full_path" ]] || continue
    resolved=$(realpath -e -- "$full_path")
    if [[ "$resolved" != "$repo_root/"* ]]; then
        printf 'Skipping path outside repository: %s\n' "$file" >&2
        continue
    fi

    local_mode=$(stat -c '%a' -- "$full_path")
    if [[ "$remote_mode" == 100755 ]] && (( (8#$local_mode & 0100) == 0 )); then
        chmod u+x -- "$full_path"
        printf 'Added owner execute bit: %s\n' "$file"
    elif [[ "$remote_mode" == 100644 ]] && (( (8#$local_mode & 0100) != 0 )); then
        chmod u-x -- "$full_path"
        printf 'Removed owner execute bit: %s\n' "$file"
    fi
done
