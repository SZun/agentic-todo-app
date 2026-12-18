# One level of subsections

Independent Study groups two study paths on one board. A parent can still hold its own todos.

## Approaches

The requested nullable sections.parent_id self-reference keeps a single todo destination and reuses existing section queries. A separate subsection table would need another destination type. Keep the flat list and group it in the client to preserve full-board movements. Use an optional parentId on reorderSections to identify even an empty sibling group unambiguously. Omitting it targets roots.

## Rules

Create and reorder only under an owned root. Reject missing or foreign parents and deeper nesting. Apply trimmed case-insensitive duplicate checks and automatic numbering within each sibling set. Require the exact sibling set on reorder. Return parentId on Section. Preserve existing operations and Todo fields. Reject todo creation against another owner's section while retaining legacy arbitrary UUID behavior. Moves continue to validate every destination.

Keep immediate delete. Remove the owner's todos for the target and its children in the transaction that removes those sections. Deleting one child leaves the parent and siblings intact. Provision fresh databases through metadata and migrate existing databases explicitly with idempotent DDL before deploying. Existing rows become roots.

## Board

Keep the monochrome cards, collapse controls and inline todo editing. Show the parent's todos first, then indented child cards with their own add-todo action. Only roots offer Add subsection. Give each sibling group a separate section drag zone and share todo drag targets, including empty lists. Preserve optimistic rollback. The current client has no browser board persistence.

## Seed and verification

Resolve the supplied GitHub login before writing. Within one transaction match titles within owner and parent, append missing rows in supplied order, and preserve existing progress. A fresh run adds one root, two children, and 8 plus 16 incomplete LOW todos without dates. Test repeat runs, absent users, isolation, validation, deletion, ordering, moves, SDL, migration and client interactions. Run all requested gates and check the local UI. Never seed production during development.
