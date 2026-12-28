# Design

How every screen looks, now and for outward. It follows [Ollama's file](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/ollama/DESIGN.md) in awesome-design-md: a white page, thin grey lines, black buttons and nothing extra. The values are at the top of [styles.css](styles.css), and nowhere else.

## Type

The spacing between letters is always 0.

| Use | Font | Size | Weight | Line height |
|---|---|---|---|---|
| Name of the screen | Nunito | 36px | 500 | 1.11 |
| Heading in a card | Nunito | 24px | 600 | 1.33 |
| Months chosen | Inter | 18px | 500 | 1.56 |
| Text, and boxes in a form | Inter | 16px | 400 | 1.5 |
| Tables, labels, small text | Inter | 14px | 400 or 500 | 1.43 |
| Buttons, tabs, statuses | Inter | 14px | 500 | 1 |
| Column headings, smallest text | Inter | 12px | 400 | 1.33 |

Nunito and Inter are the free fonts that file names in place of Apple's.

## Spacing

Only 4, 8, 12, 16, 24 and 32px. Cards have 32px inside. Buttons are 36px high with 20px at the sides, and boxes are 40px, or 36px in a table. The form screens are 720px wide.

## Corners

**Nothing is square.**

- **Fully round:** whatever is clicked or typed in, such as buttons, boxes, dropdowns, tabs, statuses, months and ticks.
- **20px:** what holds them: cards, uploaded files and open lists.

The browser's own dropdowns, calendars and tick boxes have square parts, so they aren't used. Use `Select` and `.tick`, and type dates as dd-mm-yyyy.

## Colours

| Colour | For |
|---|---|
| Black | The one main button on a screen, the step the client is on, a chosen month |
| White with a grey line | Every other button |
| Greys | Lines, and text that's less important |
| Red | Only errors |
| Green | Only what's ready or right |

No shadows and no colour blends.

## Clear without a guide

- One line under the screen's name says what to do there.
- The four steps of a claim are always shown: Months, Upload, Review, Export.
- Buttons say what they do in words, with the same icon each time. Only the bin and the arrows between years have no words.
- A button that can't be used yet has the reason beside it.
- Colour is never the only sign: an error also has its name.

## What differs from that file

| Here | There | Why |
|---|---|---|
| Cards have 20px corners | 12px | Everything is to look rounded |
| Red and green | None | It has no screens with errors |
| Less space between parts | 88px | Tables need the room |
| Tables, steps, dropdown lists, ticks | None | Made from the same parts |
