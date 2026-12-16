# Proposal

## Why

Team leads copy the board into a spreadsheet by hand every Friday to report progress to their
customer. It takes about half an hour per team each week, and the copy is out of date by Monday.
They asked for a way to take the board out of the product themselves.

## What Changes

- A board gains an **Export** action that downloads its cards as a CSV file.
- Only members of the board's workspace can export it.
- The export reflects the board at the moment of the request, filters included.

## Capabilities

### New Capabilities
- `board-export`: exporting a board's cards to a portable file.

### Modified Capabilities

None.

## Out of scope

- Scheduled or emailed exports.
- Formats other than CSV.
- Importing a CSV back into a board.

## Impact

One repo: the web app (the board page and one export endpoint). No change to existing boards,
permissions or stored data.
