# Poures Tennis Tour

For local tennis clubs with Elo ranking.

## Developement

This project is based on [gae-init](https://github.com/gae-init/gae-init).

## GCloud version

Google Cloud SDK 322.0.0 with Python 2.7.17 (see `.python-version`).

Google blocked new deployments to the Python 2.7 runtime on 31 January 2026.
The running app keeps serving, but code changes need the Python 3 runtime.

## Elo recalculation

Matches are the source of truth. `Day` and `Elo` entities are rebuilt from
them, from the earliest changed date onwards, whenever a match is created,
edited, moved or deleted. Admin > Actions has a one-time "Elo recalibration"
that rebuilds everything; its status is stored in the app Config and shown on
the App Config page.

## Tests

    python tests/rating_test.py

The Elo maths lives in `main/rating.py` and runs without App Engine.

## JSON links

- https://poures.club/api/v1/admin/match/?limit=-1
- https://poures.club/api/v1/admin/user/?limit=-1
