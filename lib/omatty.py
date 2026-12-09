#!/usr/bin/env python3
"""OmaTTY — Appearance-menu console (TTY) fonts with real bitmap mockups.

Curates the fonts people actually pick on Arch (stock default + Terminus
sizes, matching what recent archinstall Console-font menus surface via
terminus-font), renders each as a fake virtual-console mockup from the
real PSF glyphs, and writes FONT= into /etc/vconsole.conf (sudo).
terminus-font is installed up front so every carousel tile is a real face.

Also ships a TTY-safe starship profile so Omarchy's fancy prompt glyphs
do not tofu on a bitmap console.
"""

from __future__ import annotations

import argparse
import gzip
import json
import multiprocessing as mp
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any




class _PilProxy:
    """Lazy PIL module stand-in — bare Image.foo works; clear needs no pillow."""

    __slots__ = ("_name", "_mod")

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        mod = object.__getattribute__(self, "_mod")
        if mod is not None:
            return mod
        from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont

        mapping = {"Image": _Image, "ImageDraw": _ImageDraw, "ImageFont": _ImageFont}
        for key, value in mapping.items():
            object.__setattr__(globals()[key], "_mod", value)
        return object.__getattribute__(self, "_mod")

    def __getattr__(self, item: str):
        return getattr(self._load(), item)

    def __repr__(self) -> str:
        return f"<lazy PIL.{object.__getattribute__(self, '_name')}>"


Image = _PilProxy("Image")
ImageDraw = _PilProxy("ImageDraw")
ImageFont = _PilProxy("ImageFont")

PLUGIN_ID = "io.github.alxwolfenstein97.omatty"
# Clear/wipe pins this into vconsole.conf + UKI so early boot has a real face.
STOCK_FONT_STEM = "default8x16"
MENU_START = "  // omatty:start"
MENU_END = "  // omatty:end"
BASHRC_START = "# omatty:start"
BASHRC_END = "# omatty:end"
VCONSOLE_START = "# omatty:start"
VCONSOLE_END = "# omatty:end"

PSF1_MAGIC = b"\x36\x04"
PSF2_MAGIC = 0x864AB572
PSF2_HAS_UNICODE = 0x01
UNICODE_SEPARATOR = 0xFFFF
UNICODE_STARTSEQ = 0xFFFE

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

CURATED_BY_ID = {item["id"]: item for item in CURATED}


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
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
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
        os.replace(tmp, path)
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


@dataclass
class ConsoleFont:
    name: str
    width: int
    height: int
    glyphs: list[bytes]
    unicode_map: dict[int, int]  # codepoint → glyph index

    def glyph_for(self, ch: str) -> bytes | None:
        if not ch:
            return None
        cp = ord(ch)
        index = self.unicode_map.get(cp)
        if index is None and cp < len(self.glyphs):
            index = cp
        if index is None or index >= len(self.glyphs):
            return None
        return self.glyphs[index]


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


def _parse_psf1_unicode(data: bytes, offset: int, length: int) -> dict[int, int]:
    mapping: dict[int, int] = {}
    pos = offset
    for glyph in range(length):
        while pos + 1 < len(data):
            value = data[pos] | (data[pos + 1] << 8)
            pos += 2
            if value == UNICODE_SEPARATOR:
                break
            if value == UNICODE_STARTSEQ:
                # Skip combining sequence until separator.
                while pos + 1 < len(data):
                    seq = data[pos] | (data[pos + 1] << 8)
                    pos += 2
                    if seq == UNICODE_SEPARATOR:
                        break
                break
            mapping.setdefault(value, glyph)
    return mapping


def _parse_psf2_unicode(data: bytes, offset: int, length: int) -> dict[int, int]:
    mapping: dict[int, int] = {}
    pos = offset
    for glyph in range(length):
        while pos < len(data):
            # PSF2 stores UTF-8 code points terminated by 0xFF.
            if data[pos] == 0xFF:
                pos += 1
                break
            if data[pos] == 0xFE:
                # Start of a sequence — skip until 0xFF.
                pos += 1
                while pos < len(data) and data[pos] != 0xFF:
                    pos += 1
                if pos < len(data) and data[pos] == 0xFF:
                    pos += 1
                break
            # Decode one UTF-8 codepoint.
            lead = data[pos]
            if lead < 0x80:
                size = 1
            elif lead < 0xE0:
                size = 2
            elif lead < 0xF0:
                size = 3
            else:
                size = 4
            chunk = data[pos : pos + size]
            pos += size
            try:
                cp = chunk.decode("utf-8")
                if cp:
                    mapping.setdefault(ord(cp[0]), glyph)
            except UnicodeDecodeError:
                continue
    return mapping


def load_console_font(file_stem: str) -> ConsoleFont:
    path = resolve_font_file(file_stem)
    if path is None:
        raise FileNotFoundError(f"console font not installed: {file_stem}")

    data = _read_font_bytes(path)

    if len(data) >= 4 and struct.unpack_from("<I", data)[0] == PSF2_MAGIC:
        magic, version, headersize, flags, length, charsize, height, width = struct.unpack_from(
            "<8I", data
        )
        del magic, version
        glyphs = [
            data[headersize + i * charsize : headersize + (i + 1) * charsize]
            for i in range(length)
        ]
        unicode_map: dict[int, int] = {}
        if flags & PSF2_HAS_UNICODE:
            unicode_map = _parse_psf2_unicode(data, headersize + length * charsize, length)
        return ConsoleFont(path.stem.split(".")[0], width, height, glyphs, unicode_map)

    if data[:2] == PSF1_MAGIC:
        mode = data[2]
        charsize = data[3]
        length = 512 if mode & 0x01 else 256
        has_unicode = bool(mode & 0x02)
        headersize = 4
        height = charsize
        width = 8
        glyphs = [
            data[headersize + i * charsize : headersize + (i + 1) * charsize]
            for i in range(length)
        ]
        unicode_map = {}
        if has_unicode:
            unicode_map = _parse_psf1_unicode(data, headersize + length * charsize, length)
        return ConsoleFont(path.stem.split(".")[0], width, height, glyphs, unicode_map)

    raise ValueError(f"unrecognised PSF font: {path}")


def blit_glyph(
    img: Image.Image,
    font: ConsoleFont,
    ch: str,
    x: int,
    y: int,
    fg: tuple[int, int, int],
    bg: tuple[int, int, int] | None,
    scale: int,
) -> int:
    glyph = font.glyph_for(ch)
    if glyph is None:
        # Missing glyph — draw a small tofu block so gaps are obvious in the mockup.
        w, h = font.width * scale, font.height * scale
        draw = ImageDraw.Draw(img)
        if bg is not None:
            draw.rectangle((x, y, x + w - 1, y + h - 1), fill=bg)
        draw.rectangle((x + scale, y + scale, x + w - scale - 1, y + h - scale - 1), outline=fg)
        return font.width * scale

    row_bytes = (font.width + 7) // 8
    pixels = img.load()
    assert pixels is not None
    for row in range(font.height):
        row_data = glyph[row * row_bytes : (row + 1) * row_bytes]
        for col in range(font.width):
            byte = row_data[col // 8]
            bit = 0x80 >> (col % 8)
            on = bool(byte & bit)
            color = fg if on else bg
            if color is None:
                continue
            px = x + col * scale
            py = y + row * scale
            for dy in range(scale):
                for dx in range(scale):
                    pixels[px + dx, py + dy] = color
    return font.width * scale


def draw_text(
    img: Image.Image,
    font: ConsoleFont,
    text: str,
    x: int,
    y: int,
    fg: tuple[int, int, int],
    bg: tuple[int, int, int] | None,
    scale: int,
) -> None:
    cursor = x
    for ch in text:
        cursor += blit_glyph(img, font, ch, cursor, y, fg, bg, scale)


# ---------------------------------------------------------------------------
# Discovery / state
# ---------------------------------------------------------------------------


def curated_available() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in CURATED:
        present = resolve_font_file(item["file"]) is not None
        out.append({**item, "available": present})
    return out


def current_font_id() -> str | None:
    state = paths()["state"] / "current"
    if state.is_file():
        value = state.read_text(encoding="utf-8").strip()
        if value:
            return value
    # Fall back to live vconsole FONT=
    try:
        conf = read_vconsole()
    except Exception:
        return None
    match = re.search(r"^FONT=(.*)$", conf, re.M)
    if not match:
        return None
    raw = match.group(1).strip().strip('"').strip("'")
    # FONT may be a path or a stem; normalize to curated id when possible.
    stem = Path(raw).name
    stem = re.sub(r"\.(psfu?|gz)$", "", stem)
    stem = re.sub(r"\.(psfu?)$", "", stem)
    if stem in CURATED_BY_ID:
        return stem
    return stem or None


def pretty_label(font_id: str) -> str:
    item = CURATED_BY_ID.get(font_id)
    return item["label"] if item else font_id


# ---------------------------------------------------------------------------
# Mockups
# ---------------------------------------------------------------------------


def theme_colors() -> dict[str, str]:
    """Stock VGA console palette — fonts only; leave theming to OmaVT.

    Mockups stay on the kernel default 16-color set so the carousel compares
    faces, not the active desktop theme. Pair with OmaVT when you want the TTY
    palette to follow `colors.toml`.
    """
    # Same RGB as OmaVT's `default` / classic Linux VT (VGA).
    return {
        "bg": "#000000",
        "fg": "#aaaaaa",
        "accent": "#00aa00",
        "muted": "#555555",
        "green": "#00aa00",
        "cyan": "#00aaaa",
        "red": "#aa0000",
    }


def _hex_rgb(value: str) -> tuple[int, int, int]:
    h = value.lstrip("#")
    if len(h) != 6:
        h = "1a1b26"
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


@lru_cache(maxsize=None)
def try_ui_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def preview_path(font_id: str) -> Path:
    return paths()["cache"] / "previews" / f"{font_id}.png"


# Bump when PSF mockup chrome / session script changes so cached tiles re-draw.
MOCKUP_LAYOUT_VERSION = "4"


def _input_token(path: Path | None) -> str:
    if path is None:
        return "none"
    try:
        st = path.stat()
    except OSError:
        return "missing"
    return f"{st.st_mtime_ns}:{st.st_size}"


def _preview_meta_path(dest: Path) -> Path:
    return Path(str(dest) + ".meta")


def _preview_fresh(dest: Path, fingerprint: str) -> bool:
    if not dest.is_file():
        return False
    try:
        return _preview_meta_path(dest).read_text(encoding="utf-8").strip() == fingerprint
    except OSError:
        return False


def _write_preview_meta(dest: Path, fingerprint: str) -> None:
    try:
        _preview_meta_path(dest).write_text(fingerprint + "\n", encoding="utf-8")
    except OSError:
        pass


def _kernel_release() -> str:
    try:
        return subprocess.check_output(
            ["uname", "-r"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _preview_fingerprint(font_id: str) -> str:
    item = CURATED_BY_ID.get(font_id)
    font_path = resolve_font_file(item["file"]) if item else None
    return (
        f"layout:{MOCKUP_LAYOUT_VERSION}"
        f"|font:{_input_token(font_path)}"
        f"|colors:vga-default"
        f"|uname:{_kernel_release()}"
        f"|id:{font_id}"
    )


def save_png_atomic(img: Image.Image, dest: Path) -> None:
    """Write PNG via rename so the preview directory mtime updates.

    omarchy-menu-images keys its fast rows-cache on the *directory* mtime.
    Pillow's in-place overwrite does not touch that, so regenerated tiles can
    keep looking stale across reboots. A replace() updates the directory entry
    and busts that cache.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".png", dir=dest.parent)
    try:
        os.close(fd)
        img.save(tmp, format="PNG", compress_level=3)
        os.replace(tmp, dest)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def bust_image_picker_cache(preview_root: Path) -> None:
    """Invalidate omarchy-menu-images rows/thumbnails for our preview dir."""
    try:
        os.utime(preview_root, None)
    except OSError:
        pass

    cache_dir = Path(
        os.environ.get(
            "OMATTY_IMAGE_SELECTOR_CACHE",
            home() / ".cache/omarchy/image-selector",
        )
    )
    if not cache_dir.is_dir():
        return

    needle = str(preview_root.resolve())
    for path in cache_dir.iterdir():
        name = path.name
        if not (
            name.endswith(".rows")
            or name.endswith(".signature")
            or name.endswith(".fast-signature")
            or name.endswith(".rows.lock")
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if needle in text or str(preview_root) in text:
            path.unlink(missing_ok=True)

    # Drop index rows + hashed jpgs that pointed at our preview PNGs so the
    # next open re-thumbnails from the real (post-install) mockups.
    index = cache_dir / "index.tsv"
    if index.is_file():
        try:
            lines = index.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            lines = []
        kept: list[str] = []
        for line in lines:
            parts = line.split("\t")
            if parts and (needle in parts[0] or str(preview_root) in parts[0]):
                if len(parts) >= 3:
                    (cache_dir / f"{parts[2]}.jpg").unlink(missing_ok=True)
                    (cache_dir / f"{parts[2]}.jpg.lock").unlink(missing_ok=True)
                continue
            kept.append(line)
        try:
            atomic_write(index, ("\n".join(kept) + ("\n" if kept else "")))
        except OSError:
            pass


def tty_banner(tty: str = "tty1") -> str:
    """Match getty banner: Omarchy <uname -r> (ttyN). Nested VM often lands on tty1."""
    try:
        release = subprocess.check_output(
            ["uname", "-r"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.SubprocessError):
        release = "7.2.5-3-omarchy"
    return f"Omarchy {release} ({tty})"


def render_mockup(font_id: str, dest: Path | None = None) -> Path:
    """Fake /dev/tty framebuffer painted with the real PSF glyphs.

    Canvas size is fixed (like a monitor). Bigger console fonts fit fewer
    columns/rows, so the sample session gets hilariously cropped the same
    way a real TTY does — not a larger picture with airier letterspacing.

    Session script matches OmaVT (QEMU default-TTY capture): getty on tty1,
    login, single-GPU passthrough starter — only that session, no extra
    alphabet rows. Content stays inside SAFE_X for the Appearance carousel crop.
    """
    item = CURATED_BY_ID.get(font_id)
    if item is None:
        raise FileNotFoundError(f"unknown curated font: {font_id}")
    if resolve_font_file(item["file"]) is None:
        raise FileNotFoundError(
            f"console font not installed: {item['file']} (install terminus-font?)"
        )

    font = load_console_font(item["file"])
    colors = theme_colors()
    bg = _hex_rgb(colors["bg"])
    fg = _hex_rgb(colors["fg"])
    muted = _hex_rgb(colors["muted"])
    cyan = _hex_rgb(colors["cyan"])

    # Match omarchy-menu-images thumbnail size (1536×864). Side crop on the
    # 768×475 Appearance tile shaves ~8%; keep the VT pane inside that margin.
    w, h = 1536, 864
    safe_x, safe_y = 120, 56
    footer_h = 40

    # Constant zoom so glyph size alone decides how much fits — same as a
    # real framebuffer. (Shrinking scale for big faces would fit *more*
    # cells and defeat the crop.)
    scale = 2
    cell_w = max(1, font.width * scale)
    cell_h = max(1, font.height * scale)
    term_x, term_y = safe_x, safe_y
    term_w = w - safe_x * 2
    term_h = h - term_y - footer_h
    cols = max(8, term_w // cell_w)
    rows = max(3, term_h // cell_h)

    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    ui_sm = try_ui_font(18)

    # Keep session lines in sync with OmaVT (sibling extender).
    banner = tty_banner("tty1")
    prompt = "~ > "
    command = "sudo ~/vm-space/windows-11/single-gpu-start.sh"

    # Just the captured getty session — fat faces crop the path; that is enough.
    lines: list[tuple[str, tuple[int, int, int]]] = [
        (banner, fg),
        ("omarchy login: omarchy", fg),
        ("Password:", fg),
        (prompt + command, cyan),
    ]

    term_layer = Image.new("RGB", (term_w, term_h), bg)
    row_i = 0
    for text, color in lines:
        if row_i >= rows:
            break
        if text == prompt + command:
            draw_text(term_layer, font, prompt[:cols], 0, row_i * cell_h, cyan, bg, scale)
            prompt_cells = len(prompt)
            if prompt_cells < cols:
                draw_text(
                    term_layer,
                    font,
                    command[: cols - prompt_cells],
                    prompt_cells * cell_w,
                    row_i * cell_h,
                    fg,
                    bg,
                    scale,
                )
            row_i += 1
            continue
        draw_text(term_layer, font, text[:cols], 0, row_i * cell_h, color, bg, scale)
        row_i += 1

    # Block cursor on the next row when it fits.
    if row_i < rows:
        draw_text(term_layer, font, " ", 0, row_i * cell_h, fg, bg, scale)
        # Solid cell as cursor
        cursor = ImageDraw.Draw(term_layer)
        cursor.rectangle(
            (0, row_i * cell_h, cell_w - 1, (row_i + 1) * cell_h - 1),
            fill=fg,
        )

    img.paste(term_layer, (term_x, term_y))

    badge = f"{item['label']} · {font.width}x{font.height} · {cols}x{rows} cells · {item['file']}"
    draw.text((safe_x, h - 28), badge, font=ui_sm, fill=muted)

    dest = dest or preview_path(font_id)
    save_png_atomic(img, dest)
    return dest


def _preview_pool(workers: int) -> ProcessPoolExecutor:
    # See omacursor: force fork so bin/* → python3 lib/*.py workers do not
    # re-import __main__ under Python 3.14's forkserver default.
    try:
        ctx = mp.get_context("fork")
    except ValueError:
        ctx = mp.get_context()
    return ProcessPoolExecutor(max_workers=workers, mp_context=ctx)


def _preload_render() -> None:
    """Import Pillow before forking so every worker inherits it."""
    Image._load()


def _warm_one_preview(font_id: str) -> Path:
    return generate_preview(font_id, force=True)


def generate_preview(font_id: str, *, force: bool = False) -> Path:
    dest = preview_path(font_id)
    fp = _preview_fingerprint(font_id)
    if not force and _preview_fresh(dest, fp):
        return dest
    render_mockup(font_id, dest)
    _write_preview_meta(dest, fp)
    return dest


def generate_all_previews() -> list[Path]:
    out: list[Path] = []
    preview_root = paths()["cache"] / "previews"
    preview_root.mkdir(parents=True, exist_ok=True)
    wanted = {item["id"] for item in CURATED}
    for existing in preview_root.glob("*.png"):
        if existing.stem not in wanted:
            existing.unlink(missing_ok=True)
            _preview_meta_path(existing).unlink(missing_ok=True)
    # Shared across fonts — compute once so hit path stays cheap.
    uname = _kernel_release()
    dirty: list[str] = []
    for item in CURATED:
        font_id = item["id"]
        font_path = resolve_font_file(item["file"])
        fp = (
            f"layout:{MOCKUP_LAYOUT_VERSION}"
            f"|font:{_input_token(font_path)}"
            f"|colors:vga-default"
            f"|uname:{uname}"
            f"|id:{font_id}"
        )
        if _preview_fresh(preview_path(font_id), fp):
            continue
        dirty.append(font_id)
    if not dirty:
        return out
    _preload_render()
    # Respect CPU affinity (containers, taskset); fall back on older Pythons.
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 2
    workers = max(1, min(len(dirty), cpus))
    with _preview_pool(workers) as pool:
        futures = {pool.submit(_warm_one_preview, font_id): font_id for font_id in dirty}
        for fut in as_completed(futures):
            font_id = futures[fut]
            try:
                out.append(fut.result())
            except Exception as error:  # noqa: BLE001
                note(f"preview {font_id}: {error}")
    bust_image_picker_cache(preview_root)
    return out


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


def patch_vconsole(existing: str, font_stem: str) -> str:
    """Set FONT= while preserving KEYMAP / XKB* and dropping prior omatty marks."""
    cleaned = remove_marked(existing, VCONSOLE_START, VCONSOLE_END)
    lines = cleaned.splitlines()
    out: list[str] = []
    saw_font = False
    for line in lines:
        if re.match(r"^FONT=", line):
            if not saw_font:
                out.append(VCONSOLE_START)
                out.append(f"# Console font managed by omatty ({PLUGIN_ID})")
                out.append(f"FONT={font_stem}")
                out.append(VCONSOLE_END)
                saw_font = True
            continue
        out.append(line)
    if not saw_font:
        if out and out[-1].strip():
            out.append("")
        out.append(VCONSOLE_START)
        out.append(f"# Console font managed by omatty ({PLUGIN_ID})")
        out.append(f"FONT={font_stem}")
        out.append(VCONSOLE_END)
    text = "\n".join(out)
    if not text.endswith("\n"):
        text += "\n"
    return text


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



def cmd_reapply(args: argparse.Namespace) -> int:
    """Re-push current FONT= without rewriting vconsole.conf (sudo)."""
    if os.environ.get("OMATTY_SKIP_SETFONT") == "1":
        return 0
    helper = plugin_dir() / "bin" / "omatty-reapply"
    flags: list[str] = []
    if args.quiet:
        flags.append("--quiet")
    if getattr(args, "all_vts", False):
        flags.append("--all-vts")
    if helper.is_file():
        cmd = [str(helper), *flags]
        if os.geteuid() == 0:
            result = subprocess.run(cmd, check=False)
        else:
            result = subprocess.run(["sudo", *cmd], check=False)
        if result.returncode != 0 and not args.quiet:
            note("reapply failed — fbcon not ready, or no FONT= set")
        return int(result.returncode)
    conf = read_vconsole()
    match = re.search(r"^FONT=(.*)$", conf, re.M)
    if not match:
        if not args.quiet:
            note("no FONT= in vconsole.conf")
        return 0
    stem = match.group(1).strip().strip("\"'")
    return 0 if apply_setfont(stem) else 1


def set_font(font_id: str, *, quiet: bool = False, dry_run: bool = False) -> int:
    item = CURATED_BY_ID.get(font_id)
    if item is None:
        note(f"unknown font: {font_id}")
        return 1

    if resolve_font_file(item["file"]) is None:
        note(f"font file missing: {item['file']} (is terminus-font installed?)")
        return 1

    existing = read_vconsole()
    patched = patch_vconsole(existing, item["file"])
    if dry_run:
        # Show the would-be vconsole patch for inspection; 4.6 live mode won't write it.
        sys.stdout.write(patched)
        return 0

    managed_46 = omarchy_46_consolefont_managed()
    if managed_46:
        # Omarchy 4.6 provisions console fonts per display at boot/runtime.
        # Keep this as a live apply only to avoid fighting boot provisioning.
        # Avoid restarting vconsole-setup (it may reset fonts to system defaults).
        live_ok = apply_setfont(item["file"], restart_vconsole_setup=False)
        if not live_ok and not quiet:
            note(f"live setfont failed for {item['file']}")
    else:
        write_vconsole(patched)
        apply_setfont(item["file"])
        refresh_initramfs(quiet=quiet)

    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    atomic_write(state / "current", font_id + "\n")

    # Keep the TTY starship profile in place whenever a console font is set.
    install_starship_tty(quiet=True)

    if not quiet:
        if managed_46:
            note(f"applied {item['file']} live (Omarchy 4.6 manages console fonts on boot; not persisted)")
            note("switch to a real TTY (Ctrl+Alt+F3) to see it; starship TTY profile armed")
        else:
            note(f"vconsole.conf FONT={item['file']}")
            note("switch to a real TTY (Ctrl+Alt+F3) to see it; starship TTY profile armed")
    return 0


# ---------------------------------------------------------------------------
# Starship TTY profile + bashrc snippet
# ---------------------------------------------------------------------------


STARSHIP_TTY = """# TTY-safe Starship profile — managed by omatty ({plugin}).
# Loaded only on real virtual consoles (/dev/tty*) via the bashrc snippet.
# Glyphs that tofu on Terminus / default PSF fonts are swapped for fun ASCII.

add_newline = true
command_timeout = 200
format = "[$directory$git_branch$git_status]($style)$character"

[character]
error_symbol = "[x](bold cyan)"
success_symbol = "[>](bold cyan)"

[directory]
truncation_length = 2
truncation_symbol = ".../"
repo_root_style = "bold cyan"
repo_root_format = "[$repo_root]($repo_root_style)[$path]($style)[$read_only]($read_only_style) "

[git_branch]
format = "[$branch]($style) "
style = "italic cyan"

[git_status]
format     = '[$all_status]($style)'
style      = "cyan"
ahead      = "^${{count}} "
diverged   = "<>^${{ahead_count}}v${{behind_count}} "
behind     = "v${{count}} "
conflicted = "! "
up_to_date = "= "
untracked  = "? "
modified   = "* "
stashed    = ""
staged     = ""
renamed    = ""
deleted    = ""
""".format(plugin=PLUGIN_ID)


STARSHIP_SNIPPET = """# Prefer the TTY-safe starship profile on real virtual consoles so Omarchy's
# desktop glyphs (❯ ✗ ⇡  …) do not render as tofu under bitmap console fonts.
if [[ -z ${STARSHIP_CONFIG:-} ]]; then
  _omatty_tty="$(tty 2>/dev/null || true)"
  if [[ ${_omatty_tty} == /dev/tty* ]]; then
    export STARSHIP_CONFIG="${OMATTY_STARSHIP:-__STARSHIP_PATH__}"
  fi
  unset _omatty_tty
fi
"""


def install_starship_tty(*, quiet: bool = False) -> None:
    cfg = paths()["config"]
    cfg.mkdir(parents=True, exist_ok=True)
    starship_path = cfg / "starship-tty.toml"
    prebak = cfg / "starship-tty.toml.omatty-prebak"
    managed_marker = "managed by omatty"

    if starship_path.is_file():
        existing = starship_path.read_text(encoding="utf-8")
        if managed_marker not in existing.lower():
            # User (or another tool) already has a profile — preserve once.
            if not prebak.is_file():
                prebak.write_text(existing, encoding="utf-8")
                if not quiet:
                    note(f"preserved existing starship profile → {prebak}")

    atomic_write(starship_path, STARSHIP_TTY)

    snippet = STARSHIP_SNIPPET.replace("__STARSHIP_PATH__", str(starship_path))
    bashrc = paths()["bashrc"]
    existing = bashrc.read_text(encoding="utf-8") if bashrc.is_file() else ""
    existing = remove_marked(existing, BASHRC_START, BASHRC_END)
    block = f"{BASHRC_START}\n{snippet.rstrip()}\n{BASHRC_END}\n"

    # Insert before the interactive rc source when possible so STARSHIP_CONFIG
    # is set before `starship init` — also fine after, since starship reads it
    # at prompt time, but earlier is tidier.
    marker = 'source "$OMARCHY_PATH/default/bash/rc"'
    if marker in existing:
        existing = existing.replace(marker, block + "\n" + marker, 1)
    else:
        if existing and not existing.endswith("\n"):
            existing += "\n"
        existing = existing + "\n" + block

    atomic_write(bashrc, existing)
    if not quiet:
        note(f"starship TTY profile → {starship_path}")
        note(f"bashrc snippet → {bashrc}")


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


def menu_action() -> str:
    switcher = plugin_dir() / "bin" / "omatty-switcher"
    setter = plugin_dir() / "bin" / "omatty-set"
    return (
        f'font="$({switcher})"; '
        f'[[ -n $font ]] && omarchy-launch-floating-terminal-with-presentation '
        f'"{setter} $(printf %q "$font")"'
    )


STYLE_EXTENDER_BLOCKS = (
    "omacursor",
    "omaobs",
    "omaboot",
    "omavt",
    "omatty",
    "omahud",
)


def normalize_style_extender_menu_order(menu_path: Path) -> None:
    """Keep Extender rows in a stable file order.

    Each plugin's install-menu inserts at the top of the extensions object, so
    whichever service warms last wins the first slot and the Extenders submenu
    shuffles. Extract known blocks and rewrite them in a fixed sequence.
    """
    if not menu_path.is_file():
        return
    text = menu_path.read_text(encoding="utf-8")
    found: dict[str, str] = {}
    for name in STYLE_EXTENDER_BLOCKS:
        start, end = f"  // {name}:start", f"  // {name}:end"
        pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
        match = pattern.search(text)
        if not match:
            continue
        found[name] = match.group(0).strip("\n")
        text = pattern.sub("", text)
    if not found:
        return
    text = re.sub(r"\n{3,}", "\n\n", text)
    blocks = "\n\n".join(found[name] for name in STYLE_EXTENDER_BLOCKS if name in found)
    idx = text.rfind("}")
    if idx < 0:
        return
    head, tail = text[:idx].rstrip(), text[idx:]
    if head and not head.endswith("\n"):
        head += "\n"
    new = head + "\n" + blocks + "\n" + tail
    if not new.endswith("\n"):
        new += "\n"
    try:
        old = menu_path.read_text(encoding="utf-8")
    except OSError:
        old = ""
    if new != old:
        atomic_write(menu_path, new)

EXTENDER_PARENT = '  "appearance.extenders": {"icon": "\U000f03d8", "label": "Extenders"},'


def ensure_extender_parent(content: str) -> str:
    """Define the shared Appearance → Extenders row once, before its children."""
    if re.search(r'^[ \t]*"appearance\.extenders"[ \t]*:', content, re.M):
        return content
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError("menu config has no root object")
    return content[: brace + 1] + "\n" + EXTENDER_PARENT + content[brace + 1 :]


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


def install_menu_entry() -> None:
    path = paths()["menu"]
    content = path.read_text(encoding="utf-8") if path.is_file() else "{\n}\n"
    content = remove_marked(content, MENU_START, MENU_END)
    entries = [
        (
            "appearance.extenders.ttyfont",
            {
                "icon": "󰯃",
                "label": "TTYFont",
                "aliases": ["ttyfont", "vtfont", "font", "tty", "console", "vconsole", "terminus", "psf"],
                "description": "Preview console fonts (Terminus + stock) and set FONT= in vconsole.conf (sudo)",
                "action": menu_action(),
            },
        )
    ]
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError(f"menu config has no root object: {path}")
    body = [MENU_START]
    for key, value in entries:
        body.append(f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)},")
    body.append(MENU_END)
    insertion = "\n".join(body) + "\n"
    updated = content[: brace + 1] + "\n" + insertion + content[brace + 1 :]
    atomic_write(path, ensure_extender_parent(updated))


    normalize_style_extender_menu_order(path)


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


def cmd_list(_: argparse.Namespace) -> int:
    for item in curated_available():
        flag = " " if item["available"] else "!"
        print(f"{flag} {item['id']}\t{item['label']}\t{item.get('blurb', '')}")
    return 0


def cmd_current(_: argparse.Namespace) -> int:
    font_id = current_font_id()
    if not font_id:
        return 1
    print(font_id)
    return 0


def _prewarm_picker_cache(preview_root: Path) -> None:
    """Warm omarchy-menu-images' thumbnail cache in the background.

    Otherwise the first real open spends ~100 ms turning our already
    1536x864 tiles into the picker's JPEG cache. --cache-only does that and
    exits, so run it detached and at low priority: install stays quick and
    the picker opens from a warm cache.
    """
    if not preview_root.is_dir():
        return
    command = [
        "timeout",
        "120",
        "nice",
        "-n",
        "10",
        "ionice",
        "-c",
        "3",
        "omarchy-menu-images",
        "--cache-only",
        str(preview_root),
    ]
    try:
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        # A trimmed system may lack nice/ionice; the picker still works.
        try:
            subprocess.Popen(
                ["omarchy-menu-images", "--cache-only", str(preview_root)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            pass


def cmd_preview(args: argparse.Namespace) -> int:
    if args.font:
        if args.font not in CURATED_BY_ID:
            note(f"unknown font: {args.font}")
            return 1
        path = render_mockup(args.font)
        _prewarm_picker_cache(path.parent)
        print(path)
        return 0
    written = generate_all_previews()
    _prewarm_picker_cache(paths()["cache"] / "previews")
    print(len(written))
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    return set_font(args.font, quiet=args.quiet, dry_run=args.dry_run)


def cmd_show(args: argparse.Namespace) -> int:
    item = CURATED_BY_ID.get(args.font)
    if item is None:
        note(f"unknown font: {args.font}")
        return 1
    try:
        existing = read_vconsole()
    except Exception:
        existing = "KEYMAP=us\n"
    sys.stdout.write(patch_vconsole(existing, item["file"]))
    return 0


def cmd_switcher(_: argparse.Namespace) -> int:
    generate_all_previews()
    preview_dir = paths()["cache"] / "previews"
    current = current_font_id()
    selected = ""
    if current and (preview_dir / f"{current}.png").is_file():
        selected = str(preview_dir / f"{current}.png")

    cmd = [
        "omarchy-menu-images",
        # Our tiles are already 1536×864. Let the picker draw them immediately
        # and warm omarchy-menu-images' JPEG cache in the background instead of
        # blocking the open on a thumbnail pass.
        "--lazy-thumbnails",
        "--print-name",
        "--show-labels",
        "--filterable",
    ]
    if selected:
        cmd.extend(["--selected", selected])
    cmd.append(str(preview_dir))

    try:
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except FileNotFoundError:
        note("omarchy-menu-images not found")
        return 1

    choice = (result.stdout or "").strip()
    if result.returncode != 0 and not choice:
        return result.returncode or 1
    if choice:
        print(choice)
    return 0


def cmd_install_menu(_: argparse.Namespace) -> int:
    install_menu_entry()
    install_starship_tty()
    note(f"menu entry → {paths()['menu']}")
    return 0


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


def cmd_install_starship(_: argparse.Namespace) -> int:
    install_starship_tty()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omatty", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List curated console fonts").set_defaults(func=cmd_list)
    sub.add_parser("current", help="Print the active/last-set font id").set_defaults(func=cmd_current)

    preview = sub.add_parser("preview", help="Render TTY mockup PNG(s)")
    preview.add_argument("font", nargs="?", help="Font id; omit for all")
    preview.set_defaults(func=cmd_preview)

    show = sub.add_parser("show", help="Print the patched vconsole.conf for a font")
    show.add_argument("font", help="Font id")
    show.set_defaults(func=cmd_show)

    setter = sub.add_parser("set", help="Set FONT= in vconsole.conf (sudo)")
    setter.add_argument("font", help="Font id")
    setter.add_argument("--quiet", action="store_true")
    setter.add_argument("--dry-run", action="store_true")
    setter.set_defaults(func=cmd_set)

    clear = sub.add_parser(
        "clear",
        help="Remove OmaTTY console font config (and default8x16 pin on pre-4.6), drop starship TTY wiring (sudo)",
    )
    clear.add_argument("--quiet", action="store_true")
    clear.set_defaults(func=cmd_clear)

    reapply = sub.add_parser(
        "reapply",
        help="Re-push current FONT= with setfont (sudo; same poke as DRM udev)",
    )
    reapply.add_argument("--quiet", action="store_true")
    reapply.add_argument(
        "--all-vts",
        action="store_true",
        help="chvt through tty1–N (only with greeter/graphical session stopped)",
    )
    reapply.set_defaults(func=cmd_reapply)


    sub.add_parser("switcher", help="Open image picker; print chosen font id").set_defaults(
        func=cmd_switcher
    )
    sub.add_parser("install-menu", help="Add Appearance → Extenders → TTYFont + starship TTY profile").set_defaults(
        func=cmd_install_menu
    )
    sub.add_parser("sunset", help="Retire OmaTTY: drop the menu row, defer the TTY prompt to OmaVT").set_defaults(
        func=cmd_sunset
    )
    sub.add_parser("uninstall-menu", help="Remove Appearance → Extenders → TTYFont + bashrc snippet").set_defaults(
        func=cmd_uninstall_menu
    )
    sub.add_parser("install-starship", help="(Re)write TTY starship profile + bashrc snippet").set_defaults(
        func=cmd_install_starship
    )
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
