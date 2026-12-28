# Backend

The part of the tool that works behind the screens. The steps are in [plan.md](../plan.md), and the rules in the other `.md` files beside it.

## Folders

| Folder | Holds |
|---|---|
| `app/core` | Basic checks: GSTIN, HSN, amounts, dates, invoice numbers, names |
| `app/lists` | GST rates and 17(5) HSNs. The lists themselves are in `app/lists/data` |
| `app/readers` | Reads the 2B, register and master files. Never fixes or fills |
| `app/storage` | Saved data: the database tables, uploaded files, and backups |
| `app/setup` | Screens 1 to 4: clients, client box, new claim and upload |
| `app/inward` | Fills the inward side of 1A, one file for each step. Only `claim.py` reads or saves anything |
| `app/inward/review` | The Review screen: checking (`check_…`), what follows from an edit (`edit`), the client's actions with Undo (`actions`, `change`) and the sheet as shown (`listing`) |
| `app/export` | The Export screen: the last check, the summary and the JSON (`json_file` is for both sides) |
| `tests` | Tests, in the same folders as `app` |
| `tests/samples` | Makes made-up 2B, register and master files |

The folders still to come, including outward, are in [plan.md](../plan.md#folders).

**Which folder may use which:** `core` uses nothing else. `lists` and `readers` use only `core`. `storage` uses `core` and `lists`. `setup` uses all four, and `inward` uses `setup`. Outward will do the same, and the two never use each other. `export` uses them both.

## Set up

Needs Python 3.12 or later. Run from this folder.

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
```

## Test

The tests need an empty PostgreSQL database (version 16 or later), and its programs `pg_dump` and `pg_restore` in the same version as the database. **Everything in that database is deleted,** so keep one only for tests.

```bash
export TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost/gst_test
```

```bash
pytest
```

## See the made-up files in Excel

```bash
python -m tests.samples.workbooks samples
```

## Run it on a database

Settings come from the machine, never from the code:

| Setting | Holds |
|---|---|
| `DATABASE_URL` | The database, such as `postgresql+psycopg://user:password@localhost/gst` |
| `FILES_FOLDER` | A private folder for uploaded files |

Make the tables, or bring them up to date:

```bash
alembic upgrade head
```

Back up everything:

```bash
python -m app.storage.backup save backups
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
