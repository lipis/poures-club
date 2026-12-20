# Conventions

These come from how Lipis wants the site to look and feel. Follow them in
every change.

## Phones first

Most players use the site on a phone. Check every page at phone width
(about 375px) before desktop. Nothing may run off screen or squeeze.

## Colours: Open Color only

- Use the `@oc-*` Less variables from `main/static/src/style/open-color.less`
  (for example `@oc-teal-7`). No other hex values.
- `bootstrap-oc.less` maps Bootstrap and Cosmo variables to Open Color, and
  the `open-color-snap.js` Less plugin snaps `darken()`, `lighten()`, `mix()`
  and `spin()` results back onto the palette.
- Bootstrap 3 + Cosmo themselves are frozen CSS
  (`style/vendor/bootstrap3-cosmo.css`), compiled once with those
  variables. Changing a variable no longer restyles Bootstrap's own rules:
  edit the frozen file, or override the rule in our Less.
- For tints use `fade(@oc-*, N%)`, not `mix()`.
- The palette is teal and blue.

## Type

- Inter sets the text and Manrope the headings and big numbers (scores,
  Elo, stat tiles). Both are self-hosted variable fonts from npm
  (`@fontsource-variable/*`), Greek and Latin cuts only; no Google Fonts.
- The heading scale and the `@font-face` rules live in `typography.less`,
  imported last. Add a big name or number to its display list rather than
  setting `font-family` by hand.
- Headings are weight 800 (Manrope reads lighter than Inter).

## Shapes

No circles anywhere. Avatars, pills, badges, dots and chart markers are
rounded rectangles.

## Icons: Bootstrap Icons only

Use `<i class="bi bi-...">` from Bootstrap Icons. Font Awesome was removed;
don't add it or any other icon set. Flags use `flag-icons`, never emoji.

## Languages: Greek and English only

- Greek is the source text. Write Greek inside `_()` in templates and
  `i18n.gettext()` in Python, and add the English to the `EN` dict in
  `main/i18n.py`. A missing English entry falls back to Greek.
- Use `i18n.format_date`, `i18n.plural` and the `|num` filter for dates,
  plurals and numbers.
- Only Greek and English. Don't add other languages.
- Never mention languages or translation in the site's copy. The language
  switch lives in the account menu (members) and the footer (visitors), not
  in the header bar.
- Lipis is "Λύπης" in Greek (with ύ).
- Admin pages stay in English.

## Pages and styles

- One Less file per area in `main/static/src/style/`, imported from
  `style.less`. `theme.less` is imported last.
- A page's `html_class` must not clash with class names in `admin.less`.
- Surfaces show as a diagonal corner ribbon (`.surface-corner`) plus a soft
  tint.
- Anything that would need a manual Google Cloud console step is out: the
  app must work right after a deploy.

## Python

- ruff formats and lints it (`pyproject.toml`): two-space indent, single
  quotes, 100 columns. CI fails on anything `ruff check` or
  `ruff format --check` reports.
- Python packages live in `pyproject.toml` and `uv.lock`. Add one with
  `uv add <package>`, then make `main/requirements.txt` (what App Engine
  installs) with the `uv export` line in `pyproject.toml`. CI checks the two
  match.
- Keep maths and data crunching in plain modules without App Engine imports
  and test them in `tests/`.
- New text in templates needs its English entry in the same pull request.
