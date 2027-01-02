# Backend

The part of the tool that works behind the screens. The steps are in [plan.md](../plan.md), and the rules in the other `.md` files beside it.

## Folders

| Folder | Holds |
|---|---|
| `app/core` | Basic checks: GSTIN, HSN, amounts, dates, invoice numbers, names |
| `app/lists` | GST rates and 17(5) HSNs. The lists themselves are in `app/lists/data` |
| `app/readers` | Reads the 2B, GSTR-1, GSTR-3B, register and master files. Never fixes or fills |
| `app/storage` | Saved data: the database tables, uploaded files, and backups |
| `app/setup` | Accounts, and screens 1 to 3: clients, client box and new claim |
| `app/review` | What the two reviews share: saving rows, comparing and checking amounts, Undo (`change`), the sheet as shown (`listing`), and checking a whole side only if something has changed (`last_check`). `side.py` says what each side gives it |
| `app/inward`, `app/outward` | Fill their side of 1A, one file for each step. Only `claim.py` reads or saves anything |
| `app/inward/review`, `app/outward/review` | The Review screen of each side: checking (`check_…`), what follows from an edit (`edit`) and the client's actions (`actions`) |
| `app/export` | The Export screen: the last check, the summary and the JSON. Each side has its own two files, and `summary` and `json_file` are for both |
| `app/web` | The link to the screens. `routes` has one file for each screen, and `worker` does the long work in the background |
| `app/local.py` | Runs everything on one computer, with its own database. `start.bat` starts it |
| `tests` | Tests, in the same folders as `app`. `tests/screens` clicks through the screens in a real browser |
| `tests/samples` | Makes made-up 2B, GSTR-1, GSTR-3B, register and master files |

All the folders are in [plan.md](../plan.md#folders).

**Which folder may use which:** `core` uses nothing else. `lists` and `readers` use only `core`. `storage` uses `core` and `lists`. `setup` uses all four, `review` uses `setup`, and `inward` and `outward` use `review`. The two never use each other. `export` uses them both, and `web` uses everything. No other folder uses `web`.

## Set up

Needs Python 3.12 or later. Run from this folder.

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev,local]" && playwright install chromium
```

## Test

The tests need an empty PostgreSQL database (version 16 or later), and its programs `pg_dump` and `pg_restore` in the same version as the database. **Everything in that database is deleted,** so keep one only for tests.

```bash
export TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost/gst_test
```

```bash
pytest
```

To see how long 10,000 rows on each side take with five people at once, on the same test database:

```bash
python -m tests.speed
```

## See the made-up files in Excel

```bash
python -m tests.samples.workbooks samples
```

## Run it on this computer

It makes its own database, so nothing needs to be set up. On Windows, `start.bat` does this by itself.

```bash
python -m app.local
```

After changing a package in `pyproject.toml`, run `uv lock` here, as `start.bat` installs exactly what's in `uv.lock`.

To put it online, see [the main README](../README.md#put-it-online).

## Run it on a database

Settings come from the machine, never from the code:

| Setting | Holds |
|---|---|
| `DATABASE_URL` | The database, such as `postgresql+psycopg://user:password@localhost/gst` |
| `FILES_FOLDER` | A private folder for uploaded files |
| `BACKUPS_FOLDER` | Where the daily backups are. Only to show when the last one was made |

Make the tables, or bring them up to date:

```bash
alembic upgrade head
```

Start the web app:

```bash
uvicorn --factory app.web.app:from_settings
```

And beside it, the worker that reads files, fills 1A and makes the JSON. More than one can run at once:

```bash
python -m app.web.worker
```

The screens are at `http://127.0.0.1:8000`. Every request the screens can make is then listed at `http://127.0.0.1:8000/docs`.

Every request but signing in needs an account (`app/setup/accounts.py`). Run this way, accounts are made only here:

```bash
python -m app.setup.accounts add name@example.com
```

Or, where no command can be run, such as on a free host, set `ACCOUNT_EMAIL` and `ACCOUNT_PASSWORD`. The account is made when the web app starts. While they're set, that's its password, so delete `ACCOUNT_PASSWORD` once signed in.

If something breaks, the client sees a number, and the details are in the `failures` table under it.

Back up everything:

```bash
python -m app.storage.backup save backups
```

Or once a day, for as long as it runs. The last 14 are kept:

```bash
python -m app.storage.backup daily backups
```

Bring a backup back, into an empty database and folder:

```bash
python -m app.storage.backup restore backups/2025-03-31-020000
```

## Changing a table

1. Change it in `app/storage/tables`.
2. Run `alembic revision --autogenerate -m "what changed"`, and read the file it makes.
3. Run the tests. They fail if the tables and the migrations differ.

## Changing a list

1. Change the rule file: `GST_list.md` or `17(5)_list.md`.
2. Change the same row in `app/lists/data`.
3. Run the tests. They fail if the two differ.
