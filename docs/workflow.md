# Workflow

How changes get onto https://poures.club. Written for people and for AI
agents working on the repo.

## Pull requests

1. Branch from the latest `main`.
2. Make the change, with tests for anything with logic in it.
3. Run `python3 run.py -t` and, if you touched styles or scripts,
   `pnpm build` (and `pnpm check` for scripts).
4. Open a pull request. Describe the change in plain words and add phone
   and desktop screenshots for anything visible.
5. The `test` check must pass.

Merging to `main` deploys to production straight away. There's no
challenge system for a bad merge, so treat it like match point.

## For AI agents

- Tennis is the main event until further notice. The other clubs (chess,
  poker, Warcraft III...) are the undercard of a friendship for life: keep
  them secondary, and never put them ahead of tennis on any page. The one
  exception: a member who doesn't play tennis lands on their own clubs (see
  [architecture.md](architecture.md)).
- Read [conventions.md](conventions.md) before touching any page, style or
  text. The rules there (Open Color only, no circles, Bootstrap Icons only,
  Greek + English only, phones first) are firm.
- Open pull requests as drafts. Don't merge until Lipis says "merge".
- Never push to `main` directly or force-push it.
- Never commit player data (emails, phones, exports). The repo is public.
- Don't add anything that needs a manual step in the Google Cloud console.
- Every new Greek string in `_()` needs its English entry in
  `main/i18n.py` in the same change.
- Use `match_cache` instead of querying all matches.
- For screenshots, run the dev server (`pnpm dev`, or `python3 run.py -s`
  after `pnpm build`), seed a few users and matches, and capture at phone width
  (375px) and desktop width.
