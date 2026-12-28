# Backend

The part of the tool that works behind the screens. The steps are in [plan.md](../plan.md), and the rules in the other `.md` files beside it.

## Folders

| Folder | Holds |
|---|---|
| `app/core` | Basic checks: GSTIN, HSN, amounts, dates, invoice numbers, names |
| `app/lists` | GST rates and 17(5) HSNs. The lists themselves are in `app/lists/data` |
| `app/readers` | Reads the 2B, register and master files. Never fixes or fills |
| `app/setup` | Rules for the client box. The other setup screens come next |
| `tests` | Tests, in the same folders as `app` |
| `tests/samples` | Makes made-up 2B, register and master files |

The folders still to come, including outward, are in [plan.md](../plan.md#folders).

**Which folder may use which:** `core` uses nothing else. `lists` and `readers` use only `core`. `setup` uses all three. Inward and outward will use them too, but never each other.

## Set up

Needs Python 3.12 or later. Run from this folder.

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
```

## Test

```bash
pytest
```

## See the made-up files in Excel

```bash
python -m tests.samples.workbooks samples
```

## Changing a list

1. Change the rule file: `GST_list.md` or `17(5)_list.md`.
2. Change the same row in `app/lists/data`.
3. Run the tests. They fail if the two differ.
