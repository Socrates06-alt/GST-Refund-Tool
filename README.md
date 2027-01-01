# GST refund tool

Makes Statement 1A for the inverted duty refund, with its inward and outward sides in one JSON. Before the first real claim, open that JSON once in the GST utility and compare it with the tool's summary.

## Start it on a Windows computer

1. [Download the tool](https://github.com/Socrates06-alt/GST-Refund-Tool/archive/refs/heads/main.zip) and unzip it.
2. Double-click `start.bat`. If Windows warns you, click **More info**, then **Run anyway**.
3. The first time takes a few minutes and needs the internet. Then the tool opens in the browser.

Keep the black window open while you work. Close it to stop the tool. To start it again, double-click `start.bat` again.

- **There's no sign-in for now.** The tool opens at Clients, and only on this computer.
- **Everything stays on this computer,** in `%LOCALAPPDATA%\GST-Refund-Tool`. Nothing is sent anywhere. To take a newer version of the tool, download it again: the saved work stays.
- **There's no automatic backup yet.** To keep a copy, close the tool and copy that folder.

## What's here

| | Holds |
|---|---|
| [tool_order.md](tool_order.md) | What each screen does, in order |
| [setup_rules.md](setup_rules.md), [inward.md](inward.md), [GST_list.md](GST_list.md), [17(5)_list.md](<17(5)_list.md>) | The rules |
| [plan.md](plan.md) | The plan, and what's done |
| [outward_tool_order.md](outward_tool_order.md), [outward_plan.md](outward_plan.md) | The outward side: its rules step by step, and its plan |
| [backend](backend/README.md) | The part that works behind the screens |
| [frontend](frontend/README.md) | The screens |
