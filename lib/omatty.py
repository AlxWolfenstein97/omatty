#!/usr/bin/env python3
"""OmaTTY, retired: only the cleanup is left.

Older versions set the console font in /etc/vconsole.conf, added an
Appearance menu row and a TTY Starship prompt. Omarchy 4.6 sets the console
font itself and OmaVT owns the prompt, so this undoes what was written.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


# Clear/wipe pins this into vconsole.conf + UKI so early boot has a real face.
STOCK_FONT_STEM = "default8x16"
MENU_START = "  // omatty:start"
MENU_END = "  // omatty:end"
BASHRC_START = "# omatty:start"
BASHRC_END = "# omatty:end"
VCONSOLE_START = "# omatty:start"
VCONSOLE_END = "# omatty:end"


# Curated set — archinstall lists every *.gz under consolefonts; that is
# hundreds of codepage relics. We keep the stock default, kbd's Terminus,
# one broad kbd Unicode face, and every ter-v* size terminus-font ships
# (normal + bold). No ter-v12b in the package — that is the only gap.
# Bold faces matter for low vision / HiDPI TTYs; setfont -d can still
# double any of these further on the console.
CURATED: list[dict[str, str]] = [
    {
        "id": "default8x16",
        "label": "Default 8x16",
        "file": "default8x16",
        "blurb": "Arch / archinstall default",
    },
    {
        "id": "Lat2-Terminus16",
        "label": "Terminus 16 (kbd)",
        "file": "Lat2-Terminus16",
        "blurb": "Shipped with kbd — Latin-2",
    },
    {
        "id": "eurlatgr",
        "label": "EurLatGr",
        "file": "eurlatgr",
        "blurb": "Euro + Latin + Greek (kbd)",
    },
    {
        "id": "ter-v12n",
        "label": "Terminus 12",
        "file": "ter-v12n",
        "blurb": "terminus-font · compact (no bold in package)",
    },
    {
        "id": "ter-v14n",
        "label": "Terminus 14",
        "file": "ter-v14n",
        "blurb": "terminus-font",
    },
    {
        "id": "ter-v14b",
        "label": "Terminus 14 Bold",
        "file": "ter-v14b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v16n",
        "label": "Terminus 16",
        "file": "ter-v16n",
        "blurb": "terminus-font · classic",
    },
    {
        "id": "ter-v16b",
        "label": "Terminus 16 Bold",
        "file": "ter-v16b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v18n",
        "label": "Terminus 18",
        "file": "ter-v18n",
        "blurb": "terminus-font",
    },
    {
        "id": "ter-v18b",
        "label": "Terminus 18 Bold",
        "file": "ter-v18b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v20n",
        "label": "Terminus 20",
        "file": "ter-v20n",
        "blurb": "terminus-font",
    },
    {
        "id": "ter-v20b",
        "label": "Terminus 20 Bold",
        "file": "ter-v20b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v22n",
        "label": "Terminus 22",
        "file": "ter-v22n",
        "blurb": "terminus-font",
    },
    {
        "id": "ter-v22b",
        "label": "Terminus 22 Bold",
        "file": "ter-v22b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v24n",
        "label": "Terminus 24",
        "file": "ter-v24n",
        "blurb": "terminus-font · roomy",
    },
    {
        "id": "ter-v24b",
        "label": "Terminus 24 Bold",
        "file": "ter-v24b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v28n",
        "label": "Terminus 28",
        "file": "ter-v28n",
        "blurb": "terminus-font",
    },
    {
        "id": "ter-v28b",
        "label": "Terminus 28 Bold",
        "file": "ter-v28b",
        "blurb": "terminus-font · bold",
    },
    {
        "id": "ter-v32n",
        "label": "Terminus 32",
        "file": "ter-v32n",
        "blurb": "terminus-font · HiDPI TTY",
    },
    {
        "id": "ter-v32b",
        "label": "Terminus 32 Bold",
        "file": "ter-v32b",
        "blurb": "terminus-font · HiDPI bold",
    },
]


def home() -> Path:
    return Path(os.environ.get("OMATTY_HOME", Path.home())).expanduser()


def plugin_dir() -> Path:
    override = os.environ.get("OMATTY_PLUGIN_DIR")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent.parent


def consolefonts_dir() -> Path:
    override = os.environ.get("OMATTY_CONSOLEFONTS")
    if override:
        return Path(override).expanduser()
    return Path("/usr/share/kbd/consolefonts")


def vconsole_path() -> Path:
    override = os.environ.get("OMATTY_VCONSOLE")
    if override:
        return Path(override).expanduser()
    return Path("/etc/vconsole.conf")


def paths() -> dict[str, Path]:
    h = home()
    return {
        "state": Path(os.environ.get("OMATTY_STATE_DIR", h / ".local/state/omarchy/omatty")),
        "cache": Path(os.environ.get("OMATTY_CACHE_DIR", h / ".cache/omarchy/omatty")),
        "menu": h / ".config/omarchy/extensions/omarchy-menu.jsonc",
        "config": Path(os.environ.get("OMATTY_CONFIG_DIR", h / ".config/omarchy/omatty")),
        "bashrc": Path(os.environ.get("OMATTY_BASHRC", h / ".bashrc")),
        "vconsole": vconsole_path(),
        "consolefonts": consolefonts_dir(),
        "share": plugin_dir() / "share",
    }


def note(msg: str) -> None:
    print(f"omatty: {msg}", file=sys.stderr)


def atomic_write(path: Path, content: str | bytes) -> None:
    """Replace a file in one step. A link is followed and the file it points
    at is replaced, so a dotfile kept in a dotfiles folder stays linked, and
    an existing file keeps its permissions."""
    target = Path(os.path.realpath(path))
    try:
        mode = target.stat().st_mode & 0o7777
    except OSError:
        mode = 0o644
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        os.fchmod(fd, mode)
        if isinstance(content, bytes):
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
        os.replace(tmp, target)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def remove_marked(content: str, start: str, end: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end) + r"\n?", re.S)
    return pattern.sub("", content)


# ---------------------------------------------------------------------------
# PSF loader — render the real console glyphs into mockups
# ---------------------------------------------------------------------------


def _read_font_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    if path.suffix == ".gz" or raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw)
    return raw


def resolve_font_file(file_stem: str) -> Path | None:
    root = consolefonts_dir()
    candidates = [
        root / f"{file_stem}.psfu.gz",
        root / f"{file_stem}.psf.gz",
        root / f"{file_stem}.psfu",
        root / f"{file_stem}.psf",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


# ---------------------------------------------------------------------------
# Discovery / state
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Mockups
# ---------------------------------------------------------------------------


# Bump when PSF mockup chrome / session script changes so cached tiles re-draw.


# ---------------------------------------------------------------------------
# vconsole.conf + setfont
# ---------------------------------------------------------------------------


def read_vconsole() -> str:
    path = vconsole_path()
    if path.is_file() and os.access(path, os.R_OK):
        return path.read_text(encoding="utf-8")
    result = subprocess.run(
        ["sudo", "cat", "--", str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip() or f"exit {result.returncode}"
        raise RuntimeError(f"failed to read {path}: {err}")
    return result.stdout


def write_vconsole(content: str) -> None:
    path = vconsole_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.access(path.parent, os.W_OK) and (not path.exists() or os.access(path, os.W_OK)):
        atomic_write(path, content)
        return

    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        prefix="omatty-vconsole.",
        suffix=".conf",
        delete=False,
    ) as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
        staged = handle.name

    try:
        script = (
            "set -euo pipefail\n"
            f'dest={json.dumps(str(path))}\n'
            f'src={json.dumps(staged)}\n'
            'tmp=$(mktemp --tmpdir="$(dirname -- "$dest")" ".$(basename -- "$dest").omatty.XXXXXXXX")\n'
            'cp --reflink=never -- "$src" "$tmp"\n'
            'chown root:root -- "$tmp"\n'
            'chmod 644 -- "$tmp"\n'
            'mv -f -- "$tmp" "$dest"\n'
        )
        result = subprocess.run(
            ["sudo", "/bin/bash", "-c", script],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "").strip() or f"exit {result.returncode}"
            raise RuntimeError(f"failed to write {path}: {err}")
    finally:
        try:
            os.unlink(staged)
        except FileNotFoundError:
            pass


def _priv(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    """Run argv as root — direct when already elevated, else sudo.

    Wipe/uninstall prefer `elevate omatty clear` so one TTY sudo covers conf
    write + setfont + initramfs. Nested `sudo` inside clear then no-ops as root.
    """
    kwargs.setdefault("text", True)
    if os.geteuid() == 0:
        return subprocess.run(argv, check=False, **kwargs)
    return subprocess.run(["sudo", *argv], check=False, **kwargs)


def apply_setfont(
    font_stem: str,
    *,
    restart_vconsole_setup: bool = True,
    force_all_vts: bool = False,
) -> bool:
    """Push font_stem onto live VTs. True on setfont success.

    Skipped for fixtures (OMATTY_VCONSOLE) or OMATTY_SKIP_SETFONT=1.
    clear uses restart_vconsole_setup=False; force_all_vts only with OMATTY_CLEAR_CHVT=1.
    """
    if os.environ.get("OMATTY_SKIP_SETFONT") == "1":
        return True
    if vconsole_path() != Path("/etc/vconsole.conf"):
        return True
    font_path = resolve_font_file(font_stem)
    target = str(font_path) if font_path else font_stem
    if restart_vconsole_setup:
        _priv(
            ["systemctl", "restart", "systemd-vconsole-setup.service"],
            capture_output=True,
        )
    helper = plugin_dir() / "bin" / "omatty-reapply"
    if helper.is_file():
        argv = [str(helper), "--quiet"]
        if force_all_vts:
            argv.append("--force-all-vts")
        argv.append(font_stem)
        result = _priv(argv, capture_output=True)
        return result.returncode == 0
    result = _priv(["setfont", target], capture_output=True)
    return result.returncode == 0


def uki_paths() -> list[Path]:
    root = Path("/boot/EFI/Linux")
    if not root.is_dir():
        return []
    try:
        return sorted(p for p in root.glob("*.efi") if p.is_file())
    except OSError:
        return []


def _stock_font_bytes() -> bytes | None:
    path = resolve_font_file(STOCK_FONT_STEM)
    if path is None:
        return None
    try:
        return _read_font_bytes(path)
    except OSError:
        return None


def uki_consolefont_is_stock() -> bool | None:
    """True = UKI consolefont bytes match STOCK_FONT_STEM; False = not; None = unchecked."""
    if not shutil.which("lsinitcpio"):
        return None
    stock = _stock_font_bytes()
    if stock is None:
        return None
    ukis = uki_paths()
    if not ukis:
        return None
    checked = False
    for uki in ukis:
        listing = _priv(["lsinitcpio", str(uki)], capture_output=True)
        if listing.returncode != 0:
            continue
        names = listing.stdout or ""
        cand = None
        if "consolefont.psfu" in names:
            cand = "consolefont.psfu"
        elif "consolefont.psf" in names:
            cand = "consolefont.psf"
        if cand is None:
            return False
        with tempfile.TemporaryDirectory(prefix="omatty-uki-font.") as tmp:
            result = _priv(
                ["lsinitcpio", "-x", str(uki), cand],
                capture_output=True,
                cwd=tmp,
            )
            if result.returncode != 0:
                return False
            baked = Path(tmp) / cand
            if not baked.is_file():
                found = list(Path(tmp).rglob(cand))
                if not found:
                    return False
                baked = found[0]
            got = _priv(["cat", "--", str(baked)], capture_output=True, text=False)
            if got.returncode != 0 or not got.stdout:
                return False
            checked = True
            if got.stdout != stock:
                return False
    if not checked:
        return None
    return True


def refresh_initramfs(
    *,
    quiet: bool = False,
    expect_stock_consolefont: bool = False,
) -> bool:
    """Rebuild boot image/initramfs so early TTY / LUKS match vconsole FONT=.

    Prefers Omarchy 4.6's omarchy-boot-rebuild (systemd-boot or Limine). Falls
    back to legacy limine-mkinitcpio / mkinitcpio -P on older installs. Do not
    capture builder stdout (pipe can deadlock). When expect_stock_consolefont,
    require UKI consolefont bytes == STOCK_FONT_STEM.
    """
    if os.environ.get("OMATTY_SKIP_SETFONT") == "1":
        return True
    if os.environ.get("OMATTY_SKIP_INITRAMFS") == "1":
        return True
    if vconsole_path() != Path("/etc/vconsole.conf"):
        return True

    builders: list[list[str]] = []
    if shutil.which("omarchy-boot-rebuild"):
        builders.append(["omarchy-boot-rebuild"])
    if shutil.which("limine-mkinitcpio"):
        builders.append(["limine-mkinitcpio"])
    if shutil.which("mkinitcpio"):
        builders.append(["mkinitcpio", "-P"])
    # Deduplicate while preserving order (omarchy-boot-rebuild may wrap mkinitcpio).
    seen: set[tuple[str, ...]] = set()
    uniq: list[list[str]] = []
    for cmd in builders:
        key = tuple(cmd)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(cmd)
    builders = uniq
    if not builders:
        if not quiet:
            note("no omarchy-boot-rebuild/mkinitcpio found — rebuild boot image by hand after FONT= changes")
        return True

    if not quiet:
        note("rebuilding boot image so early TTY / LUKS match FONT= (may take a bit)…")

    for cmd in builders:
        if quiet:
            result = _priv(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            result = _priv(cmd)
        if result.returncode != 0:
            if not quiet:
                note(f"{' '.join(cmd)} failed (exit {result.returncode})")
            continue

        if expect_stock_consolefont:
            stock_ok = uki_consolefont_is_stock()
            if stock_ok is True:
                if not quiet:
                    note(f"UKI consolefont is {STOCK_FONT_STEM}")
            elif stock_ok is False:
                if not quiet:
                    note(f"UKI consolefont is not {STOCK_FONT_STEM} after rebuild")
                    retry = "sudo omarchy-boot-rebuild" if shutil.which("omarchy-boot-rebuild") else "sudo mkinitcpio -P"
                    note(f"  retry: {retry}")
                return False
            elif not quiet:
                note("boot image refreshed (could not verify consolefont)")
        elif not quiet:
            label = "omarchy-boot-rebuild" if cmd[0] == "omarchy-boot-rebuild" else (" ".join(cmd))
            note(f"boot image refreshed ({label})")
        return True

    if not quiet:
        retry = "sudo omarchy-boot-rebuild" if shutil.which("omarchy-boot-rebuild") else "sudo mkinitcpio -P"
        note("boot image not refreshed — early TTY may keep the old font until rebuilt")
        note(f"  later: {retry}")
    return False


# ---------------------------------------------------------------------------
# Starship TTY profile + bashrc snippet
# ---------------------------------------------------------------------------


def uninstall_starship_tty() -> None:
    bashrc = paths()["bashrc"]
    if bashrc.is_file():
        content = bashrc.read_text(encoding="utf-8")
        if BASHRC_START in content:
            atomic_write(bashrc, remove_marked(content, BASHRC_START, BASHRC_END))
    cfg = paths()["config"]
    starship = cfg / "starship-tty.toml"
    prebak = cfg / "starship-tty.toml.omatty-prebak"
    managed_marker = "managed by omatty"

    if starship.is_file():
        text = starship.read_text(encoding="utf-8")
        if managed_marker in text.lower():
            starship.unlink(missing_ok=True)
            # Restore the user's pre-OmaTTY profile when we saved one.
            if prebak.is_file():
                prebak.rename(starship)
        # else: foreign/user file — leave it alone; also leave any prebak.

    # Only remove the config dir if it is empty — never rglob-delete user files.
    if cfg.is_dir():
        try:
            next(cfg.iterdir())
        except StopIteration:
            try:
                cfg.rmdir()
            except OSError:
                pass
        except OSError:
            pass


def managed_font_stems() -> set[str]:
    """Console font stems Appearance → Extenders → TTYFont can write (ownership for clear)."""
    return {item["file"] for item in CURATED}


def strip_managed_font_lines(text: str) -> tuple[str, list[str]]:
    """Drop FONT= lines for curated / ter-v* stems (markers optional)."""
    stems = managed_font_stems()
    dropped: list[str] = []
    out: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^FONT=(.*)$", line)
        if match:
            stem = match.group(1).strip().strip("\"'")
            if stem in stems or stem.startswith("ter-v"):
                dropped.append(stem)
                continue
        out.append(line)
    cleaned = "\n".join(out)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    if cleaned and not cleaned.endswith("\n"):
        cleaned += "\n"
    elif not cleaned:
        cleaned = "\n"
    return cleaned, dropped


def non_stock_managed_stems(text: str) -> list[str]:
    """Managed FONT= stems other than STOCK_FONT_STEM still present in conf."""
    stems = managed_font_stems() - {STOCK_FONT_STEM}
    found: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^FONT=(.*)$", line)
        if not match:
            continue
        stem = match.group(1).strip().strip("\"'")
        if stem in stems or stem.startswith("ter-v"):
            found.append(stem)
    return found


def pin_stock_font(text: str) -> str:
    """Unmarked FONT=STOCK_FONT_STEM after stripping OmaTTY faces."""
    lines = [ln for ln in text.splitlines() if not re.match(r"^FONT=", ln)]
    while lines and not lines[-1].strip():
        lines.pop()
    lines.append("")
    lines.append("# Arch default console font")
    lines.append(f"FONT={STOCK_FONT_STEM}")
    text = "\n".join(lines)
    if not text.endswith("\n"):
        text += "\n"
    return text


def omarchy_46_consolefont_managed() -> bool:
    # Omarchy 4.6+ sizes console fonts per display at provisioning/runtime.
    # Don't pin default8x16 into vconsole.conf or require a stock UKI consolefont.
    override = os.environ.get("OMATTY_OMARCHY_46_CONSOLEFONT")
    if override == "1":
        return True
    if override == "0":
        return False
    # Fixture/test vconsole paths keep exercising portable patch logic.
    if vconsole_path() != Path("/etc/vconsole.conf"):
        return False
    return Path("/usr/share/omarchy/install/provisioning/console-font.sh").is_file() or shutil.which("omarchy-boot-rebuild") is not None


def clear_vconsole_font(*, quiet: bool = False) -> bool:
    """Strip OmaTTY FONT= marks/faces. On pre-4.6 systems pin STOCK_FONT_STEM.

    Returns True when vconsole.conf changed (or needed stock pin enforcement).
    On Omarchy 4.6+ (per-display Terminus provisioning / omarchy-boot-rebuild),
    leave FONT= absent after removing OmaTTY-managed lines so Omarchy's own
    console/font behavior is not overridden by a default8x16 pin.
    """
    existing = read_vconsole()
    cleaned = existing
    if VCONSOLE_START in existing:
        cleaned = remove_marked(existing, VCONSOLE_START, VCONSOLE_END)
        if not quiet:
            note("cleared omatty marker block from vconsole.conf")
    cleaned, dropped = strip_managed_font_lines(cleaned)
    if dropped and not quiet:
        note(f"stripped managed FONT= ({', '.join(dropped)})")
    pin_stock = not omarchy_46_consolefont_managed()
    if pin_stock:
        cleaned = pin_stock_font(cleaned)
    else:
        # Remove stray empty lines left by stripped blocks; keep file stable.
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        if cleaned and not cleaned.endswith("\n"):
            cleaned += "\n"
        elif not cleaned:
            cleaned = existing if existing.endswith("\n") else existing + "\n"
    if cleaned == existing:
        if not quiet:
            if pin_stock:
                note(f"vconsole.conf already FONT={STOCK_FONT_STEM}")
            else:
                note("vconsole.conf already clear of OmaTTY-managed FONT=")
        return False
    write_vconsole(cleaned)
    after = read_vconsole()
    still = non_stock_managed_stems(after)
    if still:
        raise RuntimeError(f"FONT= still managed after clear: {', '.join(still)}")
    if pin_stock and not re.search(rf"^FONT={re.escape(STOCK_FONT_STEM)}\s*$", after, re.M):
        raise RuntimeError(f"FONT={STOCK_FONT_STEM} missing after clear")
    if not quiet:
        if pin_stock:
            note(f"vconsole.conf FONT={STOCK_FONT_STEM}")
        else:
            note("vconsole.conf cleared of OmaTTY-managed FONT= (no default8x16 pin on Omarchy 4.6+)")
    return True


def _consolefont_probe_enabled() -> bool:
    # UKI consolefont byte checks only make sense on pre-4.6 limine-mkinitcpio
    # systems where OmaTTY pinned default8x16 into vconsole.conf intentionally.
    return (not omarchy_46_consolefont_managed()) and shutil.which("limine-mkinitcpio") is not None


def cmd_clear(args: argparse.Namespace) -> int:
    try:
        changed = clear_vconsole_font(quiet=bool(args.quiet))
    except Exception as error:  # noqa: BLE001
        if not args.quiet:
            note(f"could not clear vconsole FONT= ({error})")
        return 1
    uninstall_starship_tty()
    try:
        current = paths()["state"] / "current"
        if current.is_file():
            current.unlink()
    except OSError:
        pass
    # Live poke best-effort; next boot is the contract. OMATTY_CLEAR_CHVT=1 for chvt.
    pin_stock = not omarchy_46_consolefont_managed()
    if os.environ.get("OMATTY_SKIP_SETFONT") != "1":
        chvt = os.environ.get("OMATTY_CLEAR_CHVT", "") == "1"
        if pin_stock:
            live_ok = apply_setfont(
                STOCK_FONT_STEM,
                restart_vconsole_setup=False,
                force_all_vts=chvt,
            )
            if not args.quiet:
                if live_ok:
                    note(
                        f"live setfont {STOCK_FONT_STEM}"
                        + (" (chvt sweep)" if chvt else " (reboot for all gettys)")
                    )
                else:
                    note("live setfont missed — reboot after boot image refresh is enough")
        elif not args.quiet and changed:
            note("left live console font as-is (Omarchy 4.6 manages console fonts per display)")
    # Avoid an expensive boot-image rebuild when nothing changed.
    if not changed and not pin_stock:
        return 0
    if not refresh_initramfs(
        quiet=bool(args.quiet),
        expect_stock_consolefont=pin_stock and _consolefont_probe_enabled(),
    ):
        return 1
    try:
        after = read_vconsole()
        still = non_stock_managed_stems(after)
    except Exception as error:  # noqa: BLE001
        if not args.quiet:
            note(f"could not re-read vconsole.conf after boot image refresh ({error})")
        return 1
    if still:
        if not args.quiet:
            note(f"FONT= changed during boot image refresh ({', '.join(still)}) — clear failed")
        return 1
    if pin_stock and not re.search(rf"^FONT={re.escape(STOCK_FONT_STEM)}\s*$", after, re.M):
        if not args.quiet:
            note(f"FONT={STOCK_FONT_STEM} missing after boot image refresh — clear failed")
        return 1
    return 0


# ---------------------------------------------------------------------------
# Appearance menu
# ---------------------------------------------------------------------------


def prune_extender_parent(content: str) -> str:
    """Drop the shared parent once the last extender child is gone."""
    if re.search(r'"appearance\.extenders\.[^"]+"', content):
        return content
    return re.sub(
        r'^[ \t]*"appearance\.extenders"[ \t]*:[ \t]*\{[^\n]*\},[ \t]*\n?',
        "",
        content,
        flags=re.M,
    )


def uninstall_menu_entry() -> None:
    path = paths()["menu"]
    if not path.is_file():
        return
    content = path.read_text(encoding="utf-8")
    if MENU_START in content:
        content = remove_marked(content, MENU_START, MENU_END)
        atomic_write(path, prune_extender_parent(content))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def cmd_uninstall_menu(_: argparse.Namespace) -> int:
    uninstall_menu_entry()
    uninstall_starship_tty()
    return 0


def cmd_sunset(_: argparse.Namespace) -> int:
    """Retire quietly: drop the menu row, and hand the TTY prompt to OmaVT.

    The Starship TTY block is only removed when OmaVT already wrote its own, so
    a user without OmaVT keeps a working prompt until they uninstall.
    """
    uninstall_menu_entry()
    bashrc = paths()["bashrc"]
    if bashrc.is_file() and "# omavt:start" in bashrc.read_text(encoding="utf-8"):
        uninstall_starship_tty()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omatty", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    clear = sub.add_parser("clear", help="Undo an older OmaTTY's console font (sudo)")
    clear.add_argument("--quiet", action="store_true")
    clear.set_defaults(func=cmd_clear)
    sub.add_parser("sunset", help="Retire OmaTTY: drop the menu row, defer the TTY prompt to OmaVT").set_defaults(
        func=cmd_sunset)
    sub.add_parser("uninstall-menu", help="Remove the old menu row and TTY prompt").set_defaults(
        func=cmd_uninstall_menu)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BrokenPipeError:
        return 0
    except Exception as exc:  # noqa: BLE001 — CLI surface
        note(str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
