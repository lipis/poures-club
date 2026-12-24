# Conventions

This is how the site looks, feels and talks. None of it is there to annoy
you: it's what keeps a page made in a hurry on a Tuesday night looking like it
belongs. Stick to it in every change, and if a rule gets in your way, say so in
the pull request.

In a rush? Phones first, Open Color, no circles, Bootstrap Icons, Greek and
English. That's most of it.

## Phones first

Most players use the site on a phone, usually with a racket in the other hand. Check every page at phone width
(about 375px) before desktop. Nothing may run off screen or squeeze.

## Two page widths

A page is one of two widths, and only these two (`style/base/grid.css`).

- **Comfortable**, for every page unless it needs more: `.container`,
  centred, about four fifths of a big screen (`--page-width`: at least
  1170px while the screen has it, at most 1800px). Phones, tablets and
  small laptops have no room to give away, so there it is the whole screen
  with a side gutter (`--page-gutter`).
- **The edge**, for the few pages whose content needs the whole screen (the
  Elo progress chart): `.container-fluid`. A page asks for it with
  `# block container_class`; the header, the bars under it and the footer
  follow.

A page fills its width. Don't make it narrower with a `max-width` or by
centring it in `col-md-8 col-md-offset-2`: nobody likes a page that is a third or half of the screen. A small card that is the whole
page (sign-in, an error) stays a centred card.

- Give a page something to do with the room: a side column, cards side by
  side, a list in columns. `style/layout.css` has the shared helpers:
  `.page-columns` (cards dealt into as many columns as fit), `.page-aside`
  (a main part with the rest down the right side) and `.form-columns` (form
  fields side by side). Grids take `repeat(auto-fill, minmax(…, 1fr))`.
- Wide layouts start at `(--laptop-up)`, `(--desktop-up)` and `(--wide-up)`
  in `media.css`. Phones keep their one column, and the order of the page
  on a phone is the order in the template.
- Check a page at 1366, 1512, 1920 and 2560 wide as well as on a phone.
  Lines of text shouldn't run across the whole page: put prose in columns.

## Colours: Open Color only

- Use the `--oc-*` custom properties from `main/static/src/style/open-color.css`
  (for example `var(--oc-teal-7)`). No other hex values.
- `style/base/` is our base: the parts of Bootstrap 3 + Cosmo the site uses
  (grid, type, forms, buttons, tables, panels, alerts...), on Open Color.
  It's ours to edit; there is no Bootstrap package any more. A Bootstrap
  class that isn't in `base/` does nothing: add the rule there, or better,
  write the component in its own CSS file.
- For tints use `color-mix(in srgb, var(--oc-*) N%, transparent)`. Don't
  darken or lighten a colour: pick the next Open Color shade.
- The palette is teal and blue.

## Type

- Inter sets the text and Manrope the headings and big numbers (scores,
  Elo, stat tiles). Both are self-hosted variable fonts from npm
  (`@fontsource-variable/*`), Greek and Latin cuts only; no Google Fonts.
- The heading scale and the `@font-face` rules live in `typography.css`,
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
- Poures is "Πουρές" in Greek (stress on the last syllable, never "Πούρες");
  the genitive plural is "Πουρέδων".
- One word for each thing. In Greek: παίχτης (not παίκτης), club (not κλαμπ or
  λέσχη), No. 1 (not Νο 1), η παρέα for all of us. In English: player, club,
  No. 1, the crew.
- Admin pages stay in English.

## Pages and styles

- One plain CSS file per area in `main/static/src/style/`, imported from
  `style.css`; `typography.css` is imported last. Write modern CSS: nesting,
  custom properties (shared values in `:root`, such as `--ui-*`) and the
  custom media queries in `media.css` (`@media (--phone)`, `(--tablet-up)`,
  `(--tablet-down)`). Lightning CSS lowers them for older phones.
- A page's `html_class` must not clash with class names in `admin.css`.
- An admin table has no Edit buttons: the whole row opens its page
  (`.row-link`), and the rest, such as Delete, goes behind the dots at its end
  (`.admin-more`), as on Admin > Poker. A day is 'Thu 24 Dec, 03:32', with a
  year only when it isn't this one.
- As few taps as possible. What can come back goes with one tap and no
  question, with an Undo next to the message (`util.flash_undo()`); only what
  is gone for good asks first (`.btn-confirm`).
- Scripts are strict TypeScript in `main/static/src/script/`, ES modules
  started from `site/app.ts` (`initApp`). No jQuery or other DOM library: use
  the helpers in `common/dom.ts`. Bootstrap's dropdown, collapse and alert
  behaviour lives in `common/bootstrap.ts` and keeps Bootstrap's markup
  (`data-toggle`, `.open`, `.in`). Inline `<script>`s in templates may only
  use the globals set in `main.ts` (`EloChart`, `initSeg`, `page`).
- Pages change without a full reload (`common/nav.ts`): links and forms load
  the next page in the background and swap the body in place, with a short
  crossfade. The script bundle loads once, in `<head>`.
  - A link's page is fetched as soon as the link is pointed at or touched,
    and back and forward show the copy kept in memory. So a GET must never
    change anything: saving, deleting, dismissing and the like are POSTs.
    A link that does something anyway (language, sign-out) goes in
    `NOT_AHEAD` in `nav.ts`.
  - Open a page from a script with `visit(url)` from `common/nav.ts`, not
    `location.href`, so it stays in place.
  - A page script runs again on every page: add it to `initPage()` in
    `site/app.ts`. Things for the whole visit (document-level listeners) go
    in `initApp()`.
  - Timers and window/document listeners a page starts must stop when it's
    left: use `every()`, `later()` and `pageSignal()` from `common/page.ts`
    (`window.page.every` / `window.page.signal()` in inline scripts).
  - A form that lands back on its own page (a vote) takes
    `hx-swap="innerHTML show:none"`, so the page doesn't jump to the top.
  - Add `hx-boost="false"` to links and forms that must load the usual way
    (sign-in and sign-out, downloads) or that have their own script.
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
