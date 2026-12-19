# OmaTTY

**Retired.** OmaTTY used to give the text console (`Ctrl + Alt + F3`) a bigger,
readable Terminus font. Omarchy 4.6 now does that itself, so there's nothing
left for OmaTTY to do. If you want your theme's colors on the console, use
[OmaVT](https://github.com/AlxWolfenstein97/omavt).

![A console in Omarchy 4.6's own Terminus font, saying OmaTTY is retired](preview.png)

## Have it installed? Remove it

Paste this into a terminal. It asks for your password to clean up system
files that older versions wrote:

```bash
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/uninstall.sh --yes
```

Then, if you'd like console colors and a console-friendly prompt, add
[OmaVT](https://github.com/AlxWolfenstein97/omavt).

## What it was

OmaTTY was made for low vision: on sharp, high-resolution screens the
console's default font is tiny. It showed real previews of a short list of
Terminus fonts in the Appearance menu (the list idea came from archinstall's
console font menu) and saved your pick as the console font.

## Why it's retired

- **Omarchy 4.6 does the job itself.** It installs Terminus and picks the
  console font size for each screen at boot. A second tool setting the font
  would only fight it.
- **The rest moved to OmaVT.** Theme colors on the console and the plain-text
  prompt that a console can actually draw both live in OmaVT now.

## Why the repo is still here

Installed plugins update from this repository. If it were deleted, everyone
with an old OmaTTY would be stuck with a font setting fighting Omarchy's, and no way to get the cleanup. Keeping it open means an
update hands them a **retirement build** that tidies up after itself. It's
also why OmaTTY still has a marketplace card: people who find it there learn
it's retired and where to go instead.

On its next start, the retirement build:

- removes OmaTTY's entry from the Appearance menu;
- removes its console prompt, but only once OmaVT has put its own in place,
  so you're never left without one;
- sends one notification saying it's retired.

It doesn't set anything up any more. It only removes what OmaTTY itself
wrote, so there's nothing left to keep up with.

<details>
<summary><strong>What it did</strong> (for marketplace review and the curious)</summary>

OmaTTY doesn't do any of this any more. This is what it did while it worked,
for anyone reviewing the card or cleaning up an old install.

### The font picker

**Appearance > Extenders > TTYFont** showed a picture per font: a console
login drawn with that font's real bitmap glyphs, cropped the way a bigger
console font really crops the screen. The list had 20 fonts: the stock
`default8x16`, two broad kbd faces, and every Terminus size `terminus-font`
ships, 12 to 32, regular and bold (there's no bold 12).

### What it wrote

- **The console font:** a `FONT=` line in `/etc/vconsole.conf`, between
  `# omatty` markers, with `sudo`. Your keyboard layout lines were left alone.
- **A reapply rule:** `/etc/udev/rules.d/99-omatty-reapply.rules` and
  `/usr/local/lib/omatty/reapply` put the font back when the graphics driver
  took over the console at boot, which resets it.
- **A console prompt:** `~/.config/omarchy/omatty/starship-tty.toml`, a
  Starship profile with plain characters a console font can draw, and a
  marked block in `~/.bashrc` that used it only on a real console
  (`/dev/tty*`). Graphical terminals kept Omarchy's prompt.

### What's left

The retirement build only cleans up (the list above, under "Why the repo is
still here"): it writes nothing and runs nothing else. `uninstall.sh --yes`
removes everything older versions wrote:

- the `FONT=` line and the reapply rule (with `sudo`);
- the console prompt block in `~/.bashrc` and its profile;
- the Appearance menu row, cache and state;
- `python-pillow`, only if OmaTTY's install pulled it in and nothing else
  needs it;
- the plugin itself.

It leaves `terminus-font` alone, because Omarchy uses it.

### Checking it on Omarchy 4.6

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omatty.git --enable
# One "OmaTTY is retired" notification; no TTYFont row under Appearance > Extenders
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/uninstall.sh --yes
# The plugin is gone, and no FONT= line from OmaTTY is left in /etc/vconsole.conf
```

`check.sh` runs the same cleanup against copies of the files an old OmaTTY
wrote (`tests/fixture`), without touching your system.

### Credits

- [archinstall](https://github.com/archlinux/archinstall): its console font
  menu gave the idea of a short Terminus list.
- [Omarchy](https://omarchy.org/): its 4.6 console font made this plugin
  unnecessary.

</details>

## License

MIT, see [LICENSE](LICENSE).
