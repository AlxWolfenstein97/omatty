# OmaTTY

**Omarchy themes your desktop. OmaTTY picks the console font behind
Ctrl+Alt+F3 — real PSF mockups in the Appearance menu, then `FONT=` in
`/etc/vconsole.conf`.**

![OmaTTY — Terminus 32 Bold mockup, hilariously cropped like a real TTY](preview.png)

Built first for **accessibility** — low vision, a mostly-blind bastard who still
wants a usable virtual console, HiDPI / 1440p+ glass where `default8x16` is
squint-land, and reading kernel logs on Ctrl+Alt+F3 after the desktop has gone
away. Big fat Terminus clamps whip the TTY like a proper bitmap console.

**GPU passthrough / vm-curator:** when the card returns from a VM, fbcon often
resets to a tiny default before the login greeter. `systemd-vconsole-setup` can
skips busy VTs (“All allocated virtual consoles are busy”). OmaTTY’s DRM
`card*` udev rule re-runs `setfont` from your `FONT=` on the **active** VT
(plus best-effort `setfont -C` on tty1–N — **no `chvt`**). That keeps the
login VT alone so the greeter still works after a hop. Family
`arm-all-family.sh` installs that udev (`--with-drm-reapply`); family wipe /
`uninstall.sh --yes` remove it.

Observed on host after a few reboots and passthrough hops: **every getty ends
up fat and the greeter still comes up** — the active poke plus `-C` attempts are
enough in practice; a `chvt` sweep is not worth breaking the login path.
Other VTs may look small for a beat right after modeset; after settle / a
visit / the next boot they match. After a normal reboot, `vconsole.conf`
makes them all large from the start.

Opt-in only with the greeter/graphical session **stopped** (nested VM / console-only tests):
`omatty reapply --all-vts` or `OMATTY_REAPPLY_ALL=1` (refused if a greeter/graphical session is up).
Appearance → Extenders → TTYFont / plain `omatty reapply` stay greeter-safe. Brief tiny flash mid-modeset is still possible.

**Pairing:** [OmaVT](https://github.com/AlxWolfenstein97/omavt) can retint the
console palette live when you hop to a TTY (kernel `vt.default_*` via a
boot entry/cmdline plumbing for the *next* boot as well). Fat face here, theme colors there.

Stock Omarchy never sets a console font. Recent
[archinstall](https://github.com/archlinux/archinstall) builds expose a
**Console font** locales menu that lists every `*.gz` under
`/usr/share/kbd/consolefonts` (default `default8x16`, and Terminus when
`terminus-font` is around). Dumping that whole list into the picker would be
hundreds of codepage relics and a uselessly huge carousel.

OmaTTY keeps a curated Terminus-first set, pulls `terminus-font` on install so
every tile is a **real** mockup (no “pick blind, install later” dance), and
applies with explicit sudo in an interactive terminal (same pattern as other Appearance extenders).

## Goals (and honest limits)

These plugins extend Omarchy’s theme system **without requiring theme
authors — or you — to ship anything extra**. Fonts come from packages on the
machine (`kbd`, `terminus-font`); themes are not asked for font assets. The
broader “theme every surface that accepts color data” story and stop-line
live in [Chroma](https://github.com/AlxWolfenstein97/chroma).

| Goal | What that means here |
|------|----------------------|
| Zero extra theme assets | No per-theme font previews. Glyphs come from installed PSF files. |
| Extreme compatibility | Works beside any Omarchy theme; pairs with [OmaVT](https://github.com/AlxWolfenstein97/omavt) for palette. |
| Closest-to-real mockups | Actual PSF bitmaps on a top-left getty session (same script as OmaVT). Still not a live `/dev/tty` capture. |
| Carousel-safe | Mockups are 1536×864 with ~8% side inset. Session stays top-left *inside* that margin; bigger faces crop mid-command like a real framebuffer. |
| Curated, not exhaustive | archinstall lists every console font; OmaTTY keeps a Terminus-first set so the picker stays usable. |
| Snappy pickers | Mockups warm in parallel across CPU cores and **skip tiles whose font / layout haven’t changed** — reopen is near-instant. On par with Omarchy’s stock Appearance carousels. |

### Why an Appearance picker for fonts?

Fonts are not theme colors — you are choosing a face/size, not syncing
`colors.toml`. The carousel still earns its keep the same way the theme
plugins do: mockups let you compare Terminus sizes across the curated set
faster than applying each one and hopping to Ctrl+Alt+F3. Pair with
[OmaVT](https://github.com/AlxWolfenstein97/omavt) when you want the TTY
*palette* to match the desktop too.

## What you get

- **Appearance → Extenders → TTYFont** — labelled image picker (`omarchy-menu-images`).
- **Real PSF mockups** — top-left getty session painted with the font's own
  glyphs (not a lookalike TTF), so sizes read true before you apply.
- **Cropped like a TTY, not Hyprland** — fixed “glass”; bigger faces fit fewer
  columns/rows and **crop the content**. That is 1970s zoom (same framebuffer,
  hungrier cells), not compositor zoom that keeps layout and shrinks the
  viewport. Side effects on TUIs are real — fewer cells is fewer cells — and
  the mockup shows that on purpose (watch the passthrough path get eaten).
- **Every `ter-v*` weight the package ships** — 12–32, normal **and** bold
  (no `ter-v12b` upstream). `terminus-font` is installed up front.
- **Safe `vconsole.conf` patch** — only `FONT=` (inside `# omatty` markers).
  `KEYMAP` / XKB stay untouched.
- **TTY-safe Starship** — Omarchy’s desktop prompt glyphs will tofu on a
  bitmap console; OmaTTY ships a parallel profile for real `/dev/tty*` only.

## Mockups: shared session with OmaVT (real PSF paint)

Same getty script as [OmaVT](https://github.com/AlxWolfenstein97/omavt) — banner,
`omarchy` login, `~ > sudo …/single-gpu-start.sh` — but every cell is a **real
console glyph** from the PSF you are picking. Layout from a QEMU default-TTY
capture (nested Omarchy, greeter off → **tty1**; no GPU passthrough so F-keys stay
on the host). Paint stays on the **stock VGA Default** palette so the carousel
compares faces, not themes — [OmaVT](https://github.com/AlxWolfenstein97/omavt)
owns `colors.toml` → VT color.

**Compare — real default TTY vs `default8x16` mockup (same face, VGA Default):**

| Real getty (QEMU, stock `default8x16` / tty1) | OmaTTY mockup (`default8x16`) |
| --- | --- |
| ![Real Omarchy TTY on tty1 — QEMU reference](reference-tty-default.png) | ![OmaTTY default8x16 — same session, real PSF glyphs](preview-default8x16.png) |

Hero at the top is the same session on **Terminus 32 Bold** — the face the
carousel is selling for HiDPI glass (watch the path get eaten).

## Starship on a real TTY

Omarchy’s `starship.toml` is lovely under Nerd Fonts in Alacritty / Kitty /
Ghostty. On a PSF console those same glyphs are missing codepoints — tofu
blocks instead of a prompt:

| Desktop (Omarchy default) | TTY profile |
|---------------------------|-------------|
| `❯` success / `✗` error   | `>` / `x`   |
| `…/` truncation           | `.../`      |
| `⇡` `⇣` `⇕` git ahead/behind/diverged | `^` `v` `<>` |
| Nerd icons (`` `` ``)  | `!` `=` `*` |

OmaTTY writes `~/.config/omarchy/omatty/starship-tty.toml` and a marked block
in `~/.bashrc` that sets `STARSHIP_CONFIG` **only** when `tty` reports
`/dev/tty*` (Ctrl+Alt+F3 style). Graphical terminals keep the fancy profile.
Your Wayland session is untouched; the clamp only hits the virtual console.


## Marketplace consent (hooks & Appearance menu)

Installing the plugin only drops the code. Appearance menu rows and theme-set hooks
edit your Omarchy config, so they stay **opt-in**.

**Fast path (no prompts)** — from your home folder:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/install.sh --yes
```

`--yes` means: I consent — arm everything this plugin supports, skip Y/n. Interactive `./install.sh` (no `--yes`) still asks — Workshop-safe; `--yes` / arm-all are optional shortcuts.
Appearance menu helper: `./tools/install-style-menu.sh --yes`.

**Arm the whole family in one shot** (arms only what’s already installed — omit any `plugin add` you don’t want):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/arm-all-family.sh
```

**Full wipe (this plugin)** — same ease as `install.sh --yes`
(full teardown + `plugin remove`; ledger-only `pkg drop` — only packages this install
recorded pulling; pre-existing deps stay; drop may fail and the package stays if something
else still needs it — e.g. you installed Goverlay after we pulled Pillow — that’s fine):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/uninstall.sh --yes
```

**Wipe the whole family** (runs each plugin’s `uninstall.sh --yes` — same full
teardown as a single-plugin wipe; ledger-only pkg drops, no blanket shared-dep sweep —
drop may fail and stay if something else still requires the package):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh
# optional OCD: add --purge-tombstones (see Tombstones below)
```

### Tombstones (after wipe)

Harmless sticky note at `~/.local/state/omarchy/<plugin>/uninstalled`. The next
install (quiet or loud) uses it to clear same-session `/run` package-prompt
stamps / shared Pillow claims, then deletes the note. Logout/reboot clears those
stamps anyway. The menu entry stays off after wipe because armed state is gone — not
because of the stone. Normal boom-out → loud boom-in (arm-all) does **not** need
`--purge-tombstones`.

Optional OCD wipe of the notes themselves:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh --purge-tombstones
```


Interactive `./install.sh` still asks [Y/n] if you prefer. Quiet shell restarts
only restore what you already armed. `./uninstall.sh --yes` is a full wipe for
that plugin (same teardown family wipe runs); without `--yes` you get TTY
prompts for optional package drops.



## Install

Workshop-style one paste (enable + integrate; installer asks [Y/n]):

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omatty.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/install.sh
```

That clones into `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty` and arms hooks and the Appearance menu after you
confirm. Skip prompts: `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/install.sh --yes`.

Or from an existing checkout:

```bash
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/install.sh
omarchy plugin enable io.github.alxwolfenstein97.omatty
```


## Omarchy 4.6 status (important)

- **Live apply works**: OmaTTY can still apply a console font to the current VT/session.
- **Boot persistence is intentionally de-emphasized on Omarchy 4.6**: Omarchy 4.6 provisions console fonts per display during boot/startup, so a persisted OmaTTY `FONT=` fights the system. On 4.6, `omatty set` is live-only by design.
- **Boot color flashes with OmaVT are expected**: OmaVT applies kernel VT colors early (cmdline), so you may see themed VT colors during boot transitions before Omarchy finishes console/font provisioning.
- **Recommendation**: treat OmaTTY as a live/accessibility TTY-font helper on 4.6 (and use Omarchy's own console behavior for boot). If this remains messy across VM/greetd cases, deprecate/de-emphasize it in the family/theme blurbs.

## How it works

1. `bin/omatty-switcher` renders PNGs into `~/.cache/omarchy/omatty/previews/`,
   busts the image-selector thumbnail cache, then opens `omarchy-menu-images`.
2. On selection, the menu launches Omarchy’s floating terminal running `omatty-set`
   (explicit sudo). On pre-4.6 systems it patches `/etc/vconsole.conf` and restarts
   `systemd-vconsole-setup`. On Omarchy 4.6 it applies the font **live only** (no vconsole/boot-image write) because Omarchy 4.6 provisions console fonts at boot.
3. Install also drops the Starship TTY profile + bashrc snippet.

CLI:

```sh
omatty list
omatty preview              # warm all mockups
omatty switcher             # picker → prints font id
omatty show ter-v32b        # print patched vconsole.conf
omatty set ter-v32b         # apply (sudo)
omatty set ter-v32b --dry-run
omatty reapply              # setfont again from current FONT= (sudo; active VT)
omatty reapply --all-vts    # optional chvt sweep — only with greeter/graphical session stopped
omatty clear                # remove OmaTTY console font config (pre-4.6 also pins default8x16), drop starship TTY wiring (sudo)
omatty current
```

On Omarchy 4.6, `omatty set` is intentionally **live-only** (session/VT now) to avoid fighting Omarchy's per-display boot console-font provisioning; reboot will follow Omarchy's console font behavior. On older (pre-4.6) systems, `omatty set` persists `FONT=` in `vconsole.conf` and rebuilds the boot image when needed (`limine-mkinitcpio`/mkinitcpio fallback). `omatty clear` removes OmaTTY-managed `FONT=` config; on pre-4.6 it also restores the stock default and refreshes boot image when needed.

Want even larger glyphs on a live console without changing `FONT=`? `setfont -d`
doubles whatever face is loaded (horizontal + vertical).

Install does **not** force the DRM udev rule — optional for single-GPU / VFIO
hops only. Interactive `install.sh` asks y/N in the same TTY as Pillow/Terminus
(default No). Arm later anytime:

```sh
omatty install-drm
# or: ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/install.sh --with-drm-reapply
```

## Fresh VM smoke test

```sh
omarchy plugin add https://github.com/AlxWolfenstein97/omatty.git --enable
# install.sh TTY: pillow + terminus (scanned); optional DRM y/N (default N)
# Appearance → Extenders → TTYFont appears without a shell restart
# Pick ter-v32b → sudo terminal rebuilds boot image when needed; Ctrl+Alt+F3 fat; reboot → early TTY/LUKS fat too
omatty current
omatty reapply   # sudo — same helper udev uses (active VT; greeter-safe)

# Optional VFIO path:
#   omatty install-drm
#   ls /etc/udev/rules.d/99-omatty-reapply.rules /usr/local/lib/omatty/reapply

# plugin add alone + reboot → quiet restores wiring only; run install.sh / arm-all for deps/hooks
# ./uninstall.sh --yes → full teardown (optional DRM udev/helper, clear OmaTTY FONT= config, optional pkg drops if unused)
# Interactive ./uninstall.sh → TTY prompts for optional pkg drop
# Pillow drop with mangohud/goverlay installed → fails Required By; that is fine
```

## Disable vs remove

| Action | What happens |
|--------|----------------|
| `omarchy plugin disable …` | Shell service stops. No theme-set hook — last `FONT=` / DRM reapply udev stay. |
| `./uninstall.sh` then disable / remove | Menu, bashrc snippet, cache/state gone; OmaTTY-owned starship files removed (config dir kept if you left other files). Elevates `omatty clear` (clears OmaTTY-managed `FONT=`; on pre-4.6 also pins `default8x16` and refreshes boot image; `--yes` aborts plugin remove if that fails). Live gettys may keep the old face until reboot/reapply. Optional ledger `pkg drop`. |
| `omarchy pkg drop python-pillow` | Optional — only if this install recorded pulling it; may fail/stay if something else still requires it. TTY y/N on uninstall. |
| `omarchy pkg drop terminus-font` | Optional — only if this install recorded pulling it; may fail/stay if something else still requires it. |

Quiet Service install (`--quiet`): restores already-armed wiring only
(DRM udev only if already passwordless). Deps + menu consent + DRM reapply come
from interactive `install.sh`, `--yes --with-drm-reapply`, or family
`arm-all-family.sh`. Menu + `rescanPlugins` so Appearance → Extenders → TTYFont shows without a
manual shell restart.

**Full wipe** — one shot (`--yes` skips pkg Y/n, ledger-only drops of packages this install recorded pulling (may fail and stay if something else still needs them — e.g. Goverlay after Pillow), and removes the plugin):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/uninstall.sh --yes
```

## Why not every console font?

archinstall’s Console font menu is exhaustive on purpose. For an Appearance carousel we
only keep faces you can tell apart at a glance: the Arch default, two useful kbd
fonts, and every Terminus Unicode size/weight the package ships — not a full
archinstall clone, just the part that earns its keep. Mockups warm in parallel
across CPU cores and **skip tiles whose font / layout haven’t changed** — same
snappy reopen as the other Extenders.

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/check.sh
```

## Credits

- **Layout reference:** [`reference-tty-default.png`](reference-tty-default.png)
  — QEMU getty on tty1 (greeter off in a nested Omarchy VM). Same session script as
  OmaVT; this plugin paints it with real PSF glyphs on **VGA Default** (palette
  theming is OmaVT’s job). Compare mockup (same stock face):
  [`preview-default8x16.png`](preview-default8x16.png). Hero:
  **Terminus 32 Bold** ([`preview.png`](preview.png)).
- Sibling extenders: [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaVT](https://github.com/AlxWolfenstein97/omavt),
  [OmaOBS](https://github.com/AlxWolfenstein97/omaobs),
  [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaHud](https://github.com/AlxWolfenstein97/omahud),
  [Chroma](https://github.com/AlxWolfenstein97/chroma).
- [archinstall](https://github.com/archlinux/archinstall) Console font menu —
  inspiration for surfacing Terminus sizes without dumping every `*.gz`.
- [Omarchy](https://omarchy.org/) — Appearance menu image picker and floating-terminal
  sudo pattern.

## License

MIT — see [LICENSE](LICENSE).
