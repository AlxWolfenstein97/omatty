#!/usr/bin/env bash
# OmaTTY is retired; this checks the cleanup only, against files an older
# OmaTTY wrote (tests/fixture). No sudo, no real /etc or boot image.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fail=0
pass() { printf 'ok  %s\n' "$1"; }
bad()  { printf 'FAIL %s\n' "$1"; fail=1; }

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fresh() {
  rm -rf "$tmp"/*
  mkdir -p "$tmp/.config/omarchy/extensions" "$tmp/state"
  cp "$here/tests/fixture/vconsole.conf" "$tmp/vconsole.conf"
  cp "$here/tests/fixture/bashrc" "$tmp/.bashrc"
  cp "$here/tests/fixture/omarchy-menu.jsonc" "$tmp/.config/omarchy/extensions/omarchy-menu.jsonc"
}
export HOME="$tmp" OMATTY_HOME="$tmp" OMATTY_PLUGIN_DIR="$here" \
  OMATTY_STATE_DIR="$tmp/state" OMATTY_CACHE_DIR="$tmp/cache" \
  OMATTY_CONFIG_DIR="$tmp/.config/omarchy/omatty" OMATTY_BASHRC="$tmp/.bashrc" \
  OMATTY_VCONSOLE="$tmp/vconsole.conf" OMATTY_SKIP_SETFONT=1 OMATTY_SKIP_INITRAMFS=1
menu="$tmp/.config/omarchy/extensions/omarchy-menu.jsonc"

# Install runs sunset: the menu row goes, the prompt stays without OmaVT.
fresh
"$here/bin/omatty" sunset
grep -q 'omatty:start' "$menu" && bad "sunset drops the menu row" || pass "sunset drops the menu row"
grep -q 'appearance.extenders"' "$menu" && bad "sunset drops the empty Extenders parent" || pass "sunset drops the empty Extenders parent"
grep -q '# omatty:start' "$tmp/.bashrc" && pass "sunset keeps the prompt without OmaVT" || bad "sunset keeps the prompt without OmaVT"

# With OmaVT's own block, sunset hands the prompt over.
fresh
printf '# omavt:start\n# omavt:end\n' >>"$tmp/.bashrc"
"$here/bin/omatty" sunset
grep -q '# omatty:start' "$tmp/.bashrc" && bad "sunset hands the prompt to OmaVT" || pass "sunset hands the prompt to OmaVT"
grep -q '# omavt:start' "$tmp/.bashrc" && pass "OmaVT's block untouched" || bad "OmaVT's block untouched"

# Uninstall: clear the console font block, menu row and prompt.
fresh
"$here/bin/omatty" clear --quiet || true
grep -q 'omatty' "$tmp/vconsole.conf" && bad "clear removes the font block" || pass "clear removes the font block"
grep -q '^KEYMAP=us' "$tmp/vconsole.conf" && pass "clear keeps KEYMAP" || bad "clear keeps KEYMAP"
"$here/bin/omatty" uninstall-menu
grep -q 'omatty' "$menu" "$tmp/.bashrc" && bad "uninstall-menu leaves nothing" || pass "uninstall-menu leaves nothing"
grep -q '^alias ll=' "$tmp/.bashrc" && pass "user's bashrc lines kept" || bad "user's bashrc lines kept"

bash -n "$here/install.sh" "$here/uninstall.sh" && pass "scripts parse" || bad "scripts parse"
if command -v omarchy >/dev/null 2>&1; then
  omarchy plugin validate "$here" >/dev/null 2>&1 && pass "omarchy plugin validate" || bad "omarchy plugin validate"
fi

python3 "$here/tests/atomic_write_links.py" "$here/lib/omatty.py" >/dev/null \
  && pass "edits keep dotfile links and permissions" || bad "edits keep dotfile links and permissions"

(( fail )) && { echo "omatty check: FAILED"; exit 1; }
echo "omatty check: all good"
