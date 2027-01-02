# Design

How every screen looks. It follows [Ollama's file](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/ollama/DESIGN.md) in awesome-design-md: a white page, thin grey lines, black buttons and nothing extra. The values are at the top of [styles.css](styles.css), and nowhere else.

## Type

The spacing between letters is always 0.

| Use | Font | Size | Weight | Line height |
|---|---|---|---|---|
| Name of the screen | Nunito | 36px | 500 | 1.11 |
| Heading in a card | Nunito | 24px | 600 | 1.33 |
| Text, and boxes in a form | Inter | 16px | 400 | 1.5 |
| Tables, labels, small text | Inter | 14px | 400 or 500 | 1.43 |
| Buttons, tabs, statuses | Inter | 14px | 500 | 1 |
| Column headings, smallest text | Inter | 12px | 400 | 1.33 |

Nunito and Inter are the free fonts that file names in place of Apple's.

## Spacing

Only 4, 8, 12, 16, 24 and 32px. Cards have 32px inside. Buttons are 36px high with 20px at the sides, and boxes are 40px, or 36px in a table. The form screens are 720px wide, and New claim 800px.

## Corners

**Nothing is square.**

- **Fully round:** whatever is clicked or typed in, such as buttons, boxes, dropdowns, tabs, statuses and ticks.
- **20px:** what holds them: cards, uploaded files and open lists.

The browser's own dropdowns, calendars and tick boxes have square parts, so they aren't used. Use `Select` and `.tick`, and type dates as dd-mm-yyyy. A list where several can be picked has the same circle before each, and one where only one can be has a tick after it.

## Colours

| Colour | For |
|---|---|
| Black | The one main button on a screen, the step the client is on |
| White with a grey line | Every other button |
| Greys | Lines, and text that's less important |
| Red | Only errors |
| Amber | Only a suggestion to check |
| Green | Only what's ready or right |

No shadows and no colour blends.

## Clear without a guide

- No lines that explain. Names, buttons and errors must be clear by themselves.
- Only the tour explains the buttons, in a small box beside one button at a time, with a black outline around that button. One or two short sentences each. It never covers a pop-up or a list, and it can be skipped.
- A list that opens under a button is only as wide as what's in it, and at most 440px.
- A filter's list never has to be closed first. It closes once the mouse rests on a status, or on a click elsewhere.
- In a sheet, an error shows only its name, with a small info icon. Resting the mouse on it opens what the error means and what to do, and a click keeps that open. In the review, every status opens this way, Ready too. So does every error in New claim. In a pop-up, the line stays below the error.
- Every date and month is picked from the same calendar, and a date can be typed too. Its month and its year each open a list to pick from.
- Every box to type or pick in looks the same, the search included: white, with a grey border that turns black while it's used. Nothing is blue.
- Whatever opens under a button never stops the page: it moves along with its row, and closes on a click elsewhere or once the row is out of view.
- An error opens beside its name, so the names below stay in reach.
- What can be done about an error is a small button below it, in line with its text. If it's a value for a cell, the cell has the same values in a dropdown, and can still be typed in. What's for the whole row is at the bottom, below a line.
- A suggestion for one cell opens right below it: an amber dot, a short question, the value now and the new one, then **Use** in black and **Keep** in white. It never takes the keys, so the client can go on typing.
- New claim is one grey panel without a border, in four columns: a name, then its ovals, all of one length and 36px high. What's only to read, such as Claim by, has no oval.
- A file is as small as a button: a tick and its name. If something is wrong with it, the same oval turns red and has the error's name, two words, and the info icon. It stays where the file was uploaded, and never gets a line of its own. In New claim each month is one line, with its 2B, GSTR-1 and 3B. An empty place is dashed, and one that's missing is red and says so.
- What can't be undone asks once, in a list under its bin, which says what goes, in a few words.
- A button that fills many rows first shows what goes where, and the client can clear any of it. Its own button says how many rows it fills.
- Every Add button opens the same pop-up, with a cross to close it. Nothing in it is wrong until Add is pressed, and then each error is below its own box.
- In a list that opens, nothing is grey until the mouse is on it, or the arrow keys are used.
- The three steps of a claim are always shown: Files, Review, Export. All of them open at any time, even before a file is uploaded, and say what's needed first. A step that still has errors has its number, not a tick.
- The last screen stays until the next one is ready, so the page is never blank. It can't be clicked meanwhile, and fades a little if that takes long.
- Export is one card with a closed line for each part, showing only its result. Clicking a line opens it.
- Buttons say what they do in words, with the same icon each time. Only the bin, the filter, the calendar and the ? beside a title have no words. The filter and "Flagged" are black while they're on.
- Colour is never the only sign: an error also has its name.

## What differs from that file

| Here | There | Why |
|---|---|---|
| Cards have 20px corners | 12px | Everything is to look rounded |
| Red and green | None | It has no screens with errors |
| Less space between parts | 88px | Tables need the room |
| Tables, steps, dropdown lists, calendars, pop-ups, ticks | None | Made from the same parts |
