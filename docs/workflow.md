# Workflow

How a change gets from your head onto https://poures.club. It's the same for
people and for AI agents, and it's short.

## Pull requests

1. Branch from the latest `main`.
2. Make the change, with tests for anything with logic in it. Small ones are
   easier to say yes to.
3. Run `python3 run.py -t` and, if you touched styles or scripts,
   `pnpm build` (and `pnpm check` for scripts).
4. Open a pull request. Say what changes in plain words, as you'd tell a
   friend, and show it in a picture if it's something you can see. Use made-up
   players.
5. The `test` check must pass.

Merging to `main` deploys to production straight away. There's no
challenge system for a bad merge, so treat it like match point.

## For AI agents

Welcome to the crew. A few house rules:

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
- The repo is public. Never put player data (emails, phones, exports) or
  anything personal about a member in code, docs, tests, commits, pull requests
  or issues.
- Don't add anything that needs a manual step in the Google Cloud console.
- Every new Greek string in `_()` needs its English entry in
  `main/i18n.py` in the same change.
- Use `match_cache` instead of querying all matches.
- For screenshots, run the dev server (`pnpm dev`, or `python3 run.py -s`
  after `pnpm build`), seed a few users and matches, and capture at phone width
  (375px) and desktop width.
