# Python 2.7 setup (historical)

How Poures Club was built and deployed from 2021 until the App Engine Python
2.7 runtime stopped accepting deploys on 31 January 2026. These files are kept
for reference; nothing in the current build uses them.

| File | Was at |
| --- | --- |
| `app.yaml` | `main/app.yaml` (runtime `python27`, builtins `deferred`, `appstats`, `remote_api`) |
| `appengine_config.py` | `main/appengine_config.py` (vendored `main/lib`) |
| `requirements.txt`, `requirements-dev.txt` | `main/` (Flask 1.1, webargs 5, authlib 0.14) |
| `run.py` | `run.py` (gae-init 6.2.1: virtualenv + `dev_appserver.py`) |
| `bower.json` | `bower.json` (front-end libraries from registry.bower.io) |
| `tests/quick_test.py` | `tests/` (webtest smoke test) |

The toolchain was Google Cloud SDK 322.0.0 with the `app-engine-python`
component, Python 2.7.17 (`.python-version`), Node.js with gulp 4, bower and
yarn 1. Local development ran `dev_appserver.py main` through `gulp`.

The last Python 2.7 version deployed was `20230319t000036`.
