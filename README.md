# OmaTTY

> **Deprecated.** Omarchy 4.6 ships and uses the Terminus console font itself, so OmaTTY is retired. TTY colors and the Starship TTY prompt live in [OmaVT](https://github.com/AlxWolfenstein97/omavt) now. This repo stays open only to follow whatever Omarchy changes next, so the retirement build keeps cleaning up after itself.

OmaTTY used to pick the console font behind Ctrl+Alt+F3 from an Appearance menu
carousel of real PSF mockups, then write `FONT=` into `/etc/vconsole.conf`. It
was built for low vision: big Terminus faces on HiDPI glass, where
`default8x16` is too small to read.

![A console in Omarchy 4.6's own Terminus font, saying OmaTTY is retired](preview.png)

## Why it's retired

- **Omarchy 4.6 does the job itself.** It installs Terminus and sets the
  console font per display at boot. A second tool writing `FONT=` would only
  fight it.
- **The rest moved to OmaVT.** [OmaVT](https://github.com/AlxWolfenstein97/omavt)
  paints the console in your theme's colors and ships the TTY-safe Starship
  prompt (plain `>` and `x` instead of glyphs a bitmap font can't draw).

## If you still have it installed

Updating OmaTTY gets you a retirement build. It sets nothing up any more. On
its next start it:

- removes the Appearance → Extenders → TTYFont row,
- drops its own Starship TTY prompt once OmaVT has written its copy, so you
  are never left without one,
- sends one notification saying it's retired.

To remove it completely, run its uninstaller from your home folder:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/uninstall.sh --yes
```

That takes out everything older versions wrote: the `FONT=` line in
`/etc/vconsole.conf`, the old console-font udev rule, the Starship TTY block in
`~/.bashrc`, and its cache and state. It asks for sudo for the system files.
With `--yes` it also drops `python-pillow` if OmaTTY's install pulled it in;
pacman keeps it if something else still needs it. It leaves `terminus-font`
alone, because Omarchy uses it. Then install OmaVT if
you want TTY colors and the TTY prompt.

## Check on Omarchy 4.6

On a fresh Omarchy 4.6 install, or one that has an old OmaTTY:

```sh
omarchy plugin add https://github.com/AlxWolfenstein97/omatty.git --enable
# One "OmaTTY is retired" notification; no TTYFont row in Appearance → Extenders
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omatty/uninstall.sh --yes
# Plugin gone; no FONT= line from OmaTTY in /etc/vconsole.conf
```

## Credits

- Sibling extenders: [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaVT](https://github.com/AlxWolfenstein97/omavt),
  [OmaOBS](https://github.com/AlxWolfenstein97/omaobs),
  [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaHud](https://github.com/AlxWolfenstein97/omahud),
  [Chroma](https://github.com/AlxWolfenstein97/chroma),
  [OmaOffice](https://github.com/AlxWolfenstein97/omaoffice).
- [archinstall](https://github.com/archlinux/archinstall)'s console font menu
  gave the idea of a short, curated Terminus list.
- [Omarchy](https://omarchy.org/), whose 4.6 console font made this plugin
  unnecessary.

## License

MIT. See [LICENSE](LICENSE).
