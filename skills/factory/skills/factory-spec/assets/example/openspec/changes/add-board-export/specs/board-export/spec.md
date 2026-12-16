# Spec Delta

## Purpose

Lets a workspace member take a board's cards out of the product as a CSV file they can open in
any spreadsheet.

## ADDED Requirements

### Requirement: Board export to CSV
The system SHALL let a workspace member download the cards of a board as a CSV file with one row
per card and the columns title, state, assignee and last updated.

#### Scenario: Member exports a board
- **GIVEN** a board with three cards in a workspace the user belongs to
- **WHEN** the user chooses Export on that board
- **THEN** a file `<board-name>.csv` downloads with a header row and three card rows

#### Scenario: Export follows the active filters
- **GIVEN** a board filtered to the state "In Progress", showing one of its three cards
- **WHEN** the user chooses Export
- **THEN** the CSV holds the header row and that one card only

### Requirement: Export limited to workspace members
The system SHALL refuse an export request from anyone who is not a member of the board's
workspace.

#### Scenario: Outsider requests an export
- **GIVEN** a user who is not a member of the board's workspace
- **WHEN** they request the board's export endpoint directly
- **THEN** the response is 404 and no card data is returned
