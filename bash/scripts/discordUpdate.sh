#!/bin/bash

set -eu

package=$(mktemp "${TMPDIR:-/tmp}/discord-update.XXXXXX")
trap 'rm -f -- "$package"' EXIT

curl --fail --location --output "$package" \
    'https://discord.com/api/download/stable?platform=linux&format=deb'
sudo dpkg -i -- "$package"
