# Frontend

The six screens. They only show and send: every rule, error and its wording comes from the [backend](../backend/README.md), which also serves these files. There's nothing to build. Change a file, then reload the page.

| Folder or file | Holds |
|---|---|
| `styles.css` | The whole look: colours, corners, tables, buttons |
| `app/main.js` | Which address opens which screen |
| `app/api.js` | Every request to the backend |
| `app/parts.js` | What the screens share: tables, cells, tabs, pop-up lists, messages |
| `app/write.js` | How months, dates and amounts are written |
| `app/screens` | One file or folder for each screen. `client-box` has a file for each tab |
| `app/screens/review` | The sheet (`sheet` loads and saves the rows), its columns and its choices |
| `vendor`, `fonts` | Preact with htm, and Figtree, kept here so the tool works without the internet |

Outward's sheet will use the same `parts.js`, and `review/sheet.js` with its own columns.

The tests click through every screen in a real browser. They're in `backend/tests/screens`, and run with the other tests.
