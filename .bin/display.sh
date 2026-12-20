#!/bin/sh

set -eu

usage() {
    cat >&2 <<'EOF'
Usage:
  display.sh gnome get
  display.sh gnome set PERCENT
  display.sh backlight DEVICE get
  display.sh backlight DEVICE set RAW_VALUE
  display.sh backlight DEVICE on|off
  display.sh xrandr OUTPUT BRIGHTNESS
  display.sh dpms off

GNOME brightness is a percentage from 0 to 100. Backlight values are raw
integers; read max_brightness with the get command before setting a value.
Xrandr brightness is a software multiplier from 0 to 1.
EOF
    exit 2
}

is_integer() {
    case $1 in
        ''|*[!0-9]*) return 1 ;;
    esac
}

case ${1-} in
    gnome)
        case ${2-} in
            get)
                [ "$#" -eq 2 ] || usage
                exec gdbus call --session --dest org.gnome.SettingsDaemon.Power \
                    --object-path /org/gnome/SettingsDaemon/Power \
                    --method org.freedesktop.DBus.Properties.Get \
                    org.gnome.SettingsDaemon.Power.Screen Brightness
                ;;
            set)
                [ "$#" -eq 3 ] || usage
                is_integer "$3" || usage
                # Normalize leading zeroes before passing the integer to GVariant.
                value=$(printf '%s\n' "$3" | sed 's/^0*//; s/^$/0/')
                [ "${#value}" -le 3 ] && [ "$value" -le 100 ] || usage
                exec gdbus call --session --dest org.gnome.SettingsDaemon.Power \
                    --object-path /org/gnome/SettingsDaemon/Power \
                    --method org.freedesktop.DBus.Properties.Set \
                    org.gnome.SettingsDaemon.Power.Screen Brightness "<int32 $value>"
                ;;
            *) usage ;;
        esac
        ;;
    backlight)
        [ "$#" -ge 3 ] || usage
        case $2 in
            ''|.|..|*[!a-zA-Z0-9_.-]*) usage ;;
        esac
        device=/sys/class/backlight/$2
        if [ ! -d "$device" ]; then
            printf 'Backlight device not found: %s\n' "$2" >&2
            exit 1
        fi
        case $3 in
            get)
                [ "$#" -eq 3 ] || usage
                printf 'brightness: '; cat "$device/brightness"
                printf 'max_brightness: '; cat "$device/max_brightness"
                printf 'bl_power: '; cat "$device/bl_power"
                ;;
            set)
                [ "$#" -eq 4 ] || usage
                is_integer "$4" || usage
                value=$(printf '%s\n' "$4" | sed 's/^0*//; s/^$/0/')
                max=$(cat "$device/max_brightness")
                if [ "${#value}" -gt "${#max}" ] || \
                   { [ "${#value}" -eq "${#max}" ] && [ "$value" -gt "$max" ]; }; then
                    printf 'Brightness exceeds maximum: %s\n' "$max" >&2
                    exit 1
                fi
                printf '%s\n' "$value" > "$device/brightness"
                ;;
            on|off)
                [ "$#" -eq 3 ] || usage
                if [ "$3" = on ]; then power=0; else power=4; fi
                printf '%s\n' "$power" > "$device/bl_power"
                ;;
            *) usage ;;
        esac
        ;;
    xrandr)
        [ "$#" -eq 3 ] || usage
        if ! printf '%s\n' "$3" | LC_ALL=C grep -Eq '^(0([.][0-9]+)?|1([.]0+)?)$'; then
            usage
        fi
        exec xrandr --output "$2" --brightness "$3"
        ;;
    dpms)
        [ "$#" -eq 2 ] && [ "$2" = off ] || usage
        exec xset dpms force off
        ;;
    *) usage ;;
esac
