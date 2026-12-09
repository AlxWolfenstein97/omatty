#!/usr/bin/env bash
#
# OmaTTY installer. Safe to re-run: menu written once (quiet skips rewrite when
# // omatty:start markers already exist); starship TTY wiring on interactive
# install-menu. Does NOT change /etc/vconsole.conf until you pick a font (sudo).
# Pulls python-pillow + terminus-font so every curated tile is a real mockup.
#
# Flags:
#   --quiet   shell service: restore armed wiring; no package installs
#
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
quiet=0
no_pkgs=0
with_style_menu=0
with_theme_hook=0
arm_all=0
assume_yes=0
with_drm=0
for arg in "$@"; do
  case $arg in
    --with-style-menu) with_style_menu=1 ;;
    --arm-all) arm_all=1 ;;
    --yes|-y) assume_yes=1; arm_all=1 ;;
    --quiet) quiet=1; no_pkgs=1 ;;  # Service: no package installs; arm-all / interactive own deps
    --no-pkgs) no_pkgs=1 ;;
    --with-drm-reapply|--with-drm) with_drm=1 ;;
  esac
done

note() { (( quiet )) || printf 'omatty: %s\n' "$1"; }
warn() { printf 'omatty: %s\n' "$1" >&2; }

plugin_id="io.github.alxwolfenstein97.omatty"
state="$HOME/.local/state/omarchy/omatty"
runtime_dir="${XDG_RUNTIME_DIR:-/tmp}/omarchy-omatty"
pkgs_stamp="$runtime_dir/pkgs-prompted"

# Tombstone from uninstall. Disable-first in uninstall.sh means a later quiet
# Service run is a re-enable / re-add — clear tombstone + prompt stamps so the
# Appearance menu and package prompts can run again after wipe.
if [[ -f $state/uninstalled ]]; then
  # Per-plugin prompt stamps + shared Pillow claim. Claim survives an ignored
  # claim and would block pillow-only plugins (OmaBoot/OmaVT/OmaOBS) on
  # same-session reinstall — drop it with the tombstone. Shell restart does
  # *not* clear these (XDG_RUNTIME_DIR); only logout/reboot or reinstall.
  rm -f "$state/uninstalled" "$pkgs_stamp"     "$runtime_dir/drm-prompted"     "$state/udev-prompted" "$state/udev-skipped" 2>/dev/null || true
  style_rt="${XDG_RUNTIME_DIR:-/tmp}/omarchy-style-extenders"
  mkdir -p "$style_rt"
  (
    flock 8
    ledger="$style_rt/shared-pkgs-claimed"
    if [[ -f $ledger ]]; then
      grep -vxF python-pillow "$ledger" >"$ledger.tmp" 2>/dev/null || true
      if [[ -s $ledger.tmp ]]; then
        mv -f "$ledger.tmp" "$ledger"
      else
        rm -f "$ledger" "$ledger.tmp"
      fi
    fi
  ) 8>"$style_rt/pkgs.lock"
fi


mkdir -p "$state"

# --- marketplace consent: Appearance menu / theme-set hook are opt-in -----------
# Quiet Service must not write user config unless previously armed.
# Interactive asks; --with-style-menu / --with-theme-hook / --arm-all force.
# Existing hook/menu from older installs grandfather into armed-*.
arm_theme_hook=0
arm_style_menu=0
menu_file="${menu_file:-$HOME/.config/omarchy/extensions/omarchy-menu.jsonc}"
[[ -f $menu_file ]] && grep -qF '// omatty:start' "$menu_file" && arm_style_menu=1
(( with_style_menu || arm_all )) && arm_style_menu=1
[[ -f $state/armed-theme-hook ]] && arm_theme_hook=1
[[ -f $state/armed-style-menu ]] && arm_style_menu=1
if (( ! quiet && ! assume_yes )); then
  if (( ! arm_style_menu )); then
    printf '%s' "omatty: install Appearance → Extenders → TTYFont menu entry? [Y/n] "
    read -r _ans || _ans=
    case ${_ans:-Y} in [nN]|[nN][oO]) arm_style_menu=0 ;; *) arm_style_menu=1 ;; esac
  fi
fi
if (( arm_theme_hook )); then touch "$state/armed-theme-hook"; else rm -f "$state/armed-theme-hook"; fi
if (( arm_style_menu )); then touch "$state/armed-style-menu"; else rm -f "$state/armed-style-menu"; fi


chmod 755 "$here"/bin/* "$here/check.sh" \
  "$here/install.sh" "$here/uninstall.sh" 2>/dev/null || true

export OMATTY_PLUGIN_DIR="$here"

# After GPU passthrough the DRM card comes back and fbcon often resets to a
# tiny default before the login greeter. Optional — only for single-GPU/VFIO hops.
# Quiet Service: passwordless only unless --with-drm-reapply (inline).
# Arm later: ./install.sh --with-drm-reapply   or   omatty install-drm
install_drm_reapply() {
  local helper_src="$here/bin/omatty-reapply"
  local helper_dst="/usr/local/lib/omatty/reapply"
  local rule_src="$here/udev/99-omatty-reapply.rules"
  local rule_dst="/etc/udev/rules.d/99-omatty-reapply.rules"
  [[ -f $helper_src && -f $rule_src ]] || return 0

  if [[ -x $helper_dst ]] && cmp -s "$helper_src" "$helper_dst" 2>/dev/null \
      && [[ -f $rule_dst ]] && cmp -s "$rule_src" "$rule_dst" 2>/dev/null; then
    rm -f "$state/udev-skipped"
    return 0
  fi

  local script
  script=$(cat <<EOF
set -euo pipefail
install -d -m 755 /usr/local/lib/omatty
install -m 755 $(printf %q "$helper_src") $(printf %q "$helper_dst")
install -m 644 $(printf %q "$rule_src") $(printf %q "$rule_dst")
udevadm control --reload-rules >/dev/null 2>&1 || true
EOF
)

  print_drm_header() {
    printf '%s\n' 'OmaTTY — DRM font reapply (optional)'
    printf '%s\n' 'io.github.alxwolfenstein97.omatty'
    printf '%s\n' 'Appearance → Extenders → TTYFont — re-push FONT= after GPU passthrough / VFIO'
    printf '%s\n' '────────────────────────────────'
    printf '%s\n' 'Needs to install (sudo) — only useful if you hop GPUs to a VM:'
    printf '%s\n' '  • /usr/local/lib/omatty/reapply — setfont helper for DRM card-add'
    printf '%s\n' '  • /etc/udev/rules.d/99-omatty-reapply.rules — fires helper on GPU return'
    printf '%s\n' '────────────────────────────────'
    printf '%s\n' 'Skip if you never do single-GPU passthrough. Appearance → Extenders → TTYFont still works.'
    printf '%s\n' ''
  }

  # Quiet: passwordless sudo only, or explicit --with-drm-reapply (inline).
  if (( quiet )) && (( ! with_drm )); then
    if sudo -n bash -c "$script" >/dev/null 2>&1; then
      rm -f "$state/udev-skipped"
      note "DRM reapply udev armed (passwordless sudo)"
      return 0
    fi
    mkdir -p "$state"
    touch "$state/udev-skipped"
    warn "OmaTTY DRM reapply udev not armed (optional; single-GPU / VFIO only)"
    warn "  later: $here/install.sh --with-drm-reapply"
    warn "  or:    $here/bin/omatty install-drm"
    return 0
  fi

  if (( quiet )) && (( with_drm )); then
    # --with-drm-reapply under quiet: inline sudo
    if sudo bash -c "$script"; then
      rm -f "$state/udev-skipped"
      note "DRM reapply udev armed"
    else
      warn "DRM udev install failed — later: omatty install-drm"
    fi
    return 0
  fi

  # Interactive: ask unless --with-drm-reapply.
  print_drm_header
  if (( ! with_drm )); then
    local ans=
    if (( assume_yes )); then ans=N; else read -r -p "Install optional DRM reapply udev now? [y/N] " ans || true; fi
    case $ans in
      [yY]|[yY][eE][sS]) ;;
      *)
        mkdir -p "$state"
        touch "$state/udev-skipped"
        note "skipped DRM reapply udev — later: $here/install.sh --with-drm-reapply"
        note "  or: $here/bin/omatty install-drm"
        return 0
        ;;
    esac
  fi
  if sudo bash -c "$script"; then
    rm -f "$state/udev-skipped" "$state/udev-prompted"
    note "DRM card-add → setfont reapply armed (/etc/udev/rules.d/99-omatty-reapply.rules)"
    return 0
  fi
  warn "OmaTTY could not install DRM reapply udev (sudo denied) — Appearance → Extenders → TTYFont still works live"
  return 1
}

# DRM y/N lives in pull_pkgs for normal interactive install.
# --with-drm-reapply / omatty install-drm still force install_drm_reapply.
if (( with_drm )); then
  install_drm_reapply || true
fi

# Packages + optional DRM y/N in this TTY. Shared python-pillow claimed under
# flock so parallel install.sh runs do not race a Pillow pull.
pull_pkgs() {
  local -a missing=()
  local pkg
  local style_rt="${XDG_RUNTIME_DIR:-/tmp}/omarchy-style-extenders"
  local shared_ledger="$style_rt/shared-pkgs-claimed"
  local claim_tmp
  local want_drm=0
  local helper_src="$here/bin/omatty-reapply"
  local helper_dst="/usr/local/lib/omatty/reapply"
  local rule_src="$here/udev/99-omatty-reapply.rules"
  local rule_dst="/etc/udev/rules.d/99-omatty-reapply.rules"
  mkdir -p "$style_rt" "$runtime_dir" "$state"

  for pkg in "$@"; do
    pacman -Q "$pkg" &>/dev/null || missing+=("$pkg")
  done

  if [[ -f $helper_src && -f $rule_src ]] \
      && [[ ! -f $rule_dst || ! -x $helper_dst ]] \
      && [[ ! -f $state/udev-skipped ]] \
      && (( ! with_drm )); then
    want_drm=1
  fi
  # --with-drm-reapply forces install via install_drm_reapply; not this prompt.

  if ((${#missing[@]})); then
    claim_tmp=$(mktemp)
    (
      flock 8
      local claimed=""
      [[ -f $shared_ledger ]] && claimed=$(cat "$shared_ledger" 2>/dev/null || true)
      local -a still=()
      for pkg in "${missing[@]}"; do
        if [[ $pkg == python-pillow ]] && grep -qxF python-pillow <<<"$claimed"; then
          continue
        fi
        still+=("$pkg")
        if [[ $pkg == python-pillow ]]; then
          printf '%s\n' python-pillow >>"$shared_ledger"
        fi
      done
      printf '%s\n' "${still[@]}" >"$claim_tmp"
    ) 8>"$style_rt/pkgs.lock"
    mapfile -t missing <"$claim_tmp"
    rm -f "$claim_tmp"
    local -a cleaned=()
    for pkg in "${missing[@]}"; do
      [[ -n $pkg ]] && cleaned+=("$pkg")
    done
    missing=("${cleaned[@]}")
  fi

  if ((${#missing[@]} == 0)) && (( ! want_drm )); then
    rm -f "$pkgs_stamp"
    return 0
  fi

  if ((${#missing[@]})) && ! command -v omarchy >/dev/null 2>&1; then
    warn "OmaTTY needs ${missing[*]} for: Appearance → Extenders → TTYFont — console font mockups + FONT= — install manually: pacman -S ${missing[*]}"
    return 1
  fi

  ((${#missing[@]})) && note "OmaTTY needs ${missing[*]} — Appearance → Extenders → TTYFont — console font mockups + FONT="

  # Build optional DRM sudo body once (scanned — only if paths missing).
  local drm_script=""
  if (( want_drm )); then
    drm_script=$(cat <<EOF
set -euo pipefail
install -d -m 755 /usr/local/lib/omatty
install -m 755 $(printf %q "$helper_src") $(printf %q "$helper_dst")
install -m 644 $(printf %q "$rule_src") $(printf %q "$rule_dst")
udevadm control --reload-rules >/dev/null 2>&1 || true
EOF
)
  fi

  # Inline pkg add + optional DRM prompt (interactive or --yes). Prompts stay in this TTY.
  if ((${#missing[@]})); then
    printf '%s\n' "OmaTTY"
    printf '%s\n' "io.github.alxwolfenstein97.omatty"
    printf '%s\n' "Appearance → Extenders → TTYFont — console font mockups + FONT="
    printf '%s\n' "────────────────────────────────"
    printf '%s\n' "Needs to install (sudo / pacman) — only packages missing on this system:"
    for pkg in "${missing[@]}"; do
      case $pkg in
        python-pillow) printf '  • %s — %s\n' "$pkg" 'draw Font PSF carousel mockups' ;;
        terminus-font) printf '  • %s — %s\n' "$pkg" 'Terminus faces shown in Font' ;;
        *) printf '  • %s\n' "$pkg" ;;
      esac
    done
    printf '%s\n' "────────────────────────────────"
    printf '%s\n' ""
    if ! omarchy pkg add "${missing[@]}"; then
      warn "OmaTTY could not install: ${missing[*]}"
      return 1
    fi
    mkdir -p "$state"
    for pkg in "${missing[@]}"; do
      grep -qxF "$pkg" "$state/pkgs-installed" 2>/dev/null \
        || printf '%s\n' "$pkg" >>"$state/pkgs-installed"
    done
    rm -f "$pkgs_stamp"
  fi
  if (( want_drm )); then
    printf '%s\n' ""
    printf '%s\n' "Optional — DRM font reapply (single-GPU / VFIO only):"
    printf '%s\n' "  • /usr/local/lib/omatty/reapply"
    printf '%s\n' "  • /etc/udev/rules.d/99-omatty-reapply.rules"
    printf '%s\n' "Skip if you never hop a GPU to a VM. Appearance → Extenders → TTYFont still works."
    local ans=
    if (( assume_yes )); then ans=N; else read -r -p "Install optional DRM reapply udev now? [y/N] " ans || true; fi
    case $ans in
      [yY]|[yY][eE][sS])
        if sudo bash -c "$drm_script"; then
          rm -f "$state/udev-skipped"
          note "DRM reapply udev armed"
        else
          warn "DRM udev install failed — later: omatty install-drm"
        fi
        ;;
      *)
        touch "$state/udev-skipped"
        note "skipped DRM reapply — later: omatty install-drm"
        ;;
    esac
  fi
  return 0
}




# Pillow rasterises real PSF glyphs; terminus-font ships the ter-v* faces the
# carousel shows — install both before warming so every tile is a real mockup.
# Interactive / --yes: pkg add in this TTY. Quiet Service skips pkgs (no_pkgs).
if (( ! no_pkgs )); then
  pull_pkgs python-pillow terminus-font || true
fi

if (( arm_style_menu )); then
# Extenders share omarchy-menu.jsonc — flock so parallel Services don't
# clobber each other. Interactive: always install-menu. Quiet: only if our
# markers are absent (no rewrite/normalize every boot). Refresh only when written.
menu_lock="$HOME/.local/state/omarchy/style-extenders/menu.lock"
menu_sha="$HOME/.local/state/omarchy/style-extenders/menu.sha"
menu_file="$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"
mkdir -p "$(dirname "$menu_lock")"
(
  flock 9
  # Scrub Extender rows for siblings removed via plugin remove (no uninstall.sh).
  scrubbed=0
  scrub_out=$(python3 - <<'ORPHANSCRUB' || true
from pathlib import Path
import re
menu = Path.home() / ".config/omarchy/extensions/omarchy-menu.jsonc"
if not menu.is_file():
    raise SystemExit(0)
plugins = Path.home() / ".config/omarchy/plugins"
pairs = [
    ("omacursor", "io.github.alxwolfenstein97.omacursor"),
    ("omaobs", "io.github.alxwolfenstein97.omaobs"),
    ("omaboot", "io.github.alxwolfenstein97.omaboot"),
    ("omavt", "io.github.alxwolfenstein97.omavt"),
    ("omatty", "io.github.alxwolfenstein97.omatty"),
    ("omahud", "io.github.alxwolfenstein97.omahud"),
]
text = menu.read_text(encoding="utf-8")
orig = text
for marker, pid in pairs:
    if (plugins / pid).is_dir():
        continue
    start, end = f"// {marker}:start", f"// {marker}:end"
    if start not in text:
        continue
    text = re.sub(re.escape(start) + r".*?" + re.escape(end) + r"\n?", "", text, flags=re.S)
if not re.search(r'"appearance\.extenders\.[^"]+"', text):
    text = re.sub(r'^[ \t]*"appearance\.extenders"[ \t]*:[ \t]*\{[^\n]*\},[ \t]*\n?', '', text, flags=re.M)
if text != orig:
    menu.write_text(text, encoding="utf-8")
    print("scrubbed-orphan-style-menus")
ORPHANSCRUB
  )
  [[ $scrub_out == *scrubbed-orphan-style-menus* ]] && scrubbed=1
  write_menu=1
  # A pre-4.5 install still carries its old style.* row inside the marker
  # block, so marker presence alone is not enough: rewrite once after an
  # upgrade until the new Appearance → Extenders key is there.
  if (( quiet )) && [[ -f $menu_file ]] && grep -qF '// omatty:start' "$menu_file" \
     && grep -qF '"appearance.extenders.ttyfont"' "$menu_file"; then
    write_menu=0
  fi
  if (( write_menu )); then
    "$here/bin/omatty" install-menu
    if [[ -f $menu_file ]]; then
      new_sha=$(sha256sum "$menu_file" 2>/dev/null | awk '{print $1}')
      old_sha=$(cat "$menu_sha" 2>/dev/null || true)
      if [[ -n $new_sha && $new_sha != "$old_sha" ]]; then
        printf '%s\n' "$new_sha" >"$menu_sha"
        if command -v omarchy-shell >/dev/null 2>&1; then
          stamp="$HOME/.local/state/omarchy/style-extenders/menu.refresh"
          do_refresh=1
          if (( quiet )) && [[ -f $stamp ]]; then
            now=$(date +%s)
            then=$(stat -c %Y "$stamp" 2>/dev/null || echo 0)
            if (( now - then < 3 )); then
              do_refresh=0
            fi
          fi
          if (( do_refresh )); then
            touch "$stamp"
            omarchy-shell -q omarchy.menu refresh >/dev/null 2>&1 || true
            # Quiet Service installs need rescan too — otherwise Extender rows
            # (esp. OBS) stay invisible until a manual shell restart.
            omarchy-shell -q shell rescanPlugins >/dev/null 2>&1 || true
          fi
        fi
      fi
    fi
  fi
  if (( scrubbed && ! write_menu )); then
    if [[ -f $menu_file ]]; then
      new_sha=$(sha256sum "$menu_file" 2>/dev/null | awk '{print $1}')
      old_sha=$(cat "$menu_sha" 2>/dev/null || true)
      if [[ -n $new_sha && $new_sha != "$old_sha" ]]; then
        printf '%s\n' "$new_sha" >"$menu_sha"
      fi
    fi
    if command -v omarchy-shell >/dev/null 2>&1; then
      stamp="$HOME/.local/state/omarchy/style-extenders/menu.refresh"
      touch "$stamp"
      omarchy-shell -q omarchy.menu refresh >/dev/null 2>&1 || true
      omarchy-shell -q shell rescanPlugins >/dev/null 2>&1 || true
    fi
  fi
) 9>"$menu_lock"
else
  note "Appearance menu skipped — run: $here/tools/install-style-menu.sh"
fi
if (( ! quiet )); then
  note "Appearance → Extenders → TTYFont is live; if the row is missing, run: omarchy-shell shell rescanPlugins"
fi

if (( ! quiet )); then
  (
    "$here/bin/omatty" preview >/dev/null 2>&1 || true
  ) &
fi

if command -v omarchy >/dev/null 2>&1; then
  omarchy plugin enable "$plugin_id" >/dev/null 2>&1 || true
fi

note "done — Appearance > Extenders > TTYFont, or '$here/bin/omatty switcher'"
note "Appearance picker uses Omarchy's floating terminal for sudo on apply (explicit sudo)"
exit 0
