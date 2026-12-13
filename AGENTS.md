# Repository notes (Base44 dev environment)

## Run

```bash
docker compose -f docker-compose.base44.yml up -d
```

- Streamlit dev server on host port 3000 (`/_stcore/health` is the health endpoint).
- Python 3.11 in the container; `pip install -r requirements.txt` runs on every
  container start, so dependency edits only need a container restart.
- File watching is enabled (`--server.runOnSave --server.fileWatcherType poll`),
  so source edits rerun the app without a restart.
- The app entry point is `app.py` (`streamlit_app.py` just delegates to it).

## Sign-in gate

`app.py` stops at `auth.render_login_page()` until an Auth0 OIDC user is signed
in. Auth0 settings live in `.streamlit/secrets.toml`, which is git-ignored;
`.streamlit/secrets.toml.example` documents the required shape. Without that
file the app boots and renders the sign-in screen only — every screen behind
the gate needs real Auth0 credentials (see `AUTH0_SETUP.md`).

## Data

SQLite files (`lunatick.db`, `*.db`) are created in the repo working directory
and are git-ignored. The app defaults to `storage.data_backend = "sqlite"`;
the Supabase path activates only when that secret is set.

## Tests

The suite is plain Python scripts (no pytest runner, except `test_moon.py`
which imports pytest and therefore needs it installed):

```bash
docker compose -f docker-compose.base44.yml exec -T web \
  sh -c 'for f in test_*.py; do python "$f" || echo "FAIL $f"; done'
```

`test_track_calendar_static.py` and `test_bottom_nav_layout.py` assert
markers/markup that the current code no longer contains.

## Known inconsistency

`app.py` reloads `cosmic_cards` when `CARD_MODULE_VERSION != "birth_chart_horoscope_v1"`,
but `cosmic_cards.py` defines `"birth_chart_svg_v2"`, so the module is reloaded
on every run.
