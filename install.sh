#!/usr/bin/env bash
#
# OmaTTY is retired. Omarchy 4.6 ships and uses the Terminus console font
# itself, and OmaVT owns TTY colors plus the Starship TTY prompt.
#
# This installer no longer sets anything up. Run by the shell service on every
# start, it removes OmaTTY's Appearance menu row, hands the Starship TTY block
# to OmaVT when OmaVT is installed, and says so once. uninstall.sh still cleans
# up everything an older OmaTTY wrote (console font, DRM udev rule, state).
#
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
state="$HOME/.local/state/omarchy/omatty"
mkdir -p "$state"

python3 "$here/lib/omatty.py" sunset >/dev/null 2>&1 || true
omarchy-shell -q omarchy.menu refresh >/dev/null 2>&1 || true

message="OmaTTY is retired: Omarchy 4.6 ships the Terminus console font, and OmaVT now owns TTY colors and the Starship prompt. Remove OmaTTY with its uninstall.sh, then install OmaVT if you want those."
if [[ ! -f $state/sunset-notified ]]; then
  touch "$state/sunset-notified"
  if command -v notify-send >/dev/null 2>&1; then
    notify-send -a OmaTTY "OmaTTY is retired" "$message" >/dev/null 2>&1 || true
  fi
fi
[[ " $* " == *" --quiet "* ]] || printf 'omatty: %s\n' "$message"
exit 0
