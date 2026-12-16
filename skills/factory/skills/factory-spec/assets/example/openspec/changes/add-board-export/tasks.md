# Tasks

Each numbered group is one card, carrying the `Spec:` line shown under it.

## 1. Export endpoint

`Spec: openspec/changes/add-board-export — Board export to CSV; Export limited to workspace members`

- [ ] 1.1 Add the export endpoint on the board query, with the viewer's filters, and verify the endpoint test returns the header and one row per visible card
- [ ] 1.2 Refuse non-members with 404 and verify the permission test for an outsider passes

## 2. Export action on the board page

`Spec: openspec/changes/add-board-export — Board export to CSV`

- [ ] 2.1 Add the Export action that calls the endpoint with the active filters and verify the page test downloads `<board-name>.csv`

## Workflow follow-up

- Archive the change when the last card merges, so `openspec/specs/board-export/spec.md` records the behaviour.
