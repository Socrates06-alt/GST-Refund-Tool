# GST refund tool

Makes Statement 1A for the inverted duty refund, with its inward and outward sides in one JSON. Before the first real claim, open that JSON once in the GST utility and compare it with the tool's summary.

## Start it on a Windows computer

1. [Download the tool](https://github.com/Socrates06-alt/GST-Refund-Tool/archive/refs/heads/main.zip) and unzip it.
2. Double-click `start.bat`. If Windows warns you, click **More info**, then **Run anyway**.
3. The first time takes a few minutes and needs the internet. Then the tool opens in the browser.

Keep the black window open while you work. Close it to stop the tool. To start it again, double-click `start.bat` again.

- **The first time, choose an email and a password.** Any email works, such as your Gmail. Choose a new password, not your Gmail one. Both stay on this computer.
- **Password forgotten?** Close the tool and double-click `new-password.bat`. The saved work stays.
- **Everything stays on this computer,** in `%LOCALAPPDATA%\GST-Refund-Tool`. Nothing is sent anywhere. To take a newer version of the tool, download it again: the saved work stays.
- **Everything is backed up once a day** while the tool is open, and the last 14 backups are kept in the `backups` folder there. To bring one back, close the tool and double-click `restore-backup.bat`.
- **Keep a copy elsewhere too,** such as on a USB drive: copy the newest folder in `backups`. If this computer breaks, its backups go with it. The copies hold client data.

## Put it online

It needs a small Linux server (2 GB of memory or more) with [Docker](https://docs.docker.com/engine/install), and a web address that points to it. Ports 80 and 443 must be open. On the server:

```bash
git clone https://github.com/Socrates06-alt/GST-Refund-Tool.git
```

```bash
sh GST-Refund-Tool/online/start.sh
```

It asks for the web address, then for your email and a new password. The tool is then at that address, always over https. Only who has an account can open it, and everyone with an account sees every client.

| To | Run on the server, in `GST-Refund-Tool/online` |
|---|---|
| Take a newer version | `git pull`, then `sh start.sh` |
| Add a person | `docker compose exec web python -m app.setup.accounts add name@example.com` |
| Set a new password | `docker compose exec web python -m app.setup.accounts password name@example.com` |
| Remove a person | `docker compose exec web python -m app.setup.accounts remove name@example.com` |
| Bring a backup back | `sh restore-backup.sh` |
| Copy the backups out | `docker compose cp backup:/saved/backups .` |

**Turn on the hosting company's own daily backups too.** The tool's backups are on the same server, so they go if the server does. Never delete `online/.env`: it has the password of the database.

## What's here

| | Holds |
|---|---|
| [tool_order.md](tool_order.md) | What each screen does, in order |
| [setup_rules.md](setup_rules.md), [inward.md](inward.md), [GST_list.md](GST_list.md), [17(5)_list.md](<17(5)_list.md>) | The rules |
| [plan.md](plan.md) | The plan, and what's done |
| [outward_tool_order.md](outward_tool_order.md), [outward_plan.md](outward_plan.md) | The outward side: its rules step by step, and its plan |
| [backend](backend/README.md) | The part that works behind the screens |
| [frontend](frontend/README.md) | The screens |
| `online` | Puts the tool online |
