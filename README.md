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

Installed plugins update from this repository. If it were deleted or
archived, everyone with an old OmaTTY would be stuck with a font setting
fighting Omarchy's, and no way to get the cleanup. Keeping it open means an
update hands them a **retirement build** that tidies up after itself. It's
also why OmaTTY still has a marketplace card: people who find it there learn
it's retired and where to go instead.

On its next start, the retirement build:

- removes OmaTTY's entry from the Appearance menu;
- removes its console prompt, but only once OmaVT has put its own in place,
  so you're never left without one;
- sends one notification saying it's retired.

It doesn't set anything up any more. The repo will keep following Omarchy's
changes so that build keeps working.

<details>
<summary><strong>How it works</strong> (for marketplace review and the curious)</summary>

### The retirement build

The shell service runs `install.sh --quiet` at every shell start. It runs
`lib/omatty.py sunset`, which removes the Appearance > Extenders > TTYFont
row and, only if `~/.bashrc` already has OmaVT's `# omavt:start` block,
removes OmaTTY's Starship console block. Then it refreshes the menu and sends
one `notify-send` notification (remembered in
`~/.local/state/omarchy/omatty/sunset-notified`). Nothing else is written.

The old command line (`omatty set`, `preview` and the rest) is still in
`bin/` and `lib/` and still works if run by hand, but nothing runs it any
more.

### What `uninstall.sh --yes` removes

Everything older versions wrote:

- the `FONT=` line OmaTTY put in `/etc/vconsole.conf`, and its console-font
  udev rule (with `sudo`);
- the Starship console block in `~/.bashrc` and its profile;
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

### Credits

- [archinstall](https://github.com/archlinux/archinstall): its console font
  menu gave the idea of a short Terminus list.
- [Omarchy](https://omarchy.org/): its 4.6 console font made this plugin
  unnecessary.

</details>

## License

MIT, see [LICENSE](LICENSE).
