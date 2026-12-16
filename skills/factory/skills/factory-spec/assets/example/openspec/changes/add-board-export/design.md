# Design

## Context

Boards are rendered from one query that already applies the viewer's filters and permissions.
The export should reuse it, so an export can never show a card the page would not.

## Goals / Non-Goals

**Goals:**
- One CSV per request, built from the same query as the page.

**Non-Goals:**
- Background jobs or stored export files.

## Decisions

- **Stream the CSV from the request.** Boards hold at most a few thousand cards, so a synchronous
  response is fast enough. Alternative considered: a background job writing a file and emailing a
  link. Rejected: more moving parts and a stored copy of customer data for no gain at this size.

## Risks / Trade-offs

- A very large board makes a slow request. Limited by the page's existing card cap; if that cap is
  raised, revisit the background-job option.
