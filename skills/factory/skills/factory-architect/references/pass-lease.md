# The architect pass lease

Any number of architect sessions may run at once: the owner's terminal, a chat thread, a cloud
session. Only one of them **schedules passes**. That session writes the hand log and runs the pass
writes; every other session is **interactive only**. It answers, reads, rules and drafts, and
writes no pass hand log (it logs its own rulings, proposals and hand actions as interactive rows,
[several-architects.md](several-architects.md)). The lease is how they agree, without any session having to know about the
others.

## Semantics

* One row per workspace (`WORKGROUP` binding): `holder`, `acquired_at`, `heartbeat_at`, `ttl`.
* **TTL = 2 × the pass cadence** (`scripts/pass_lease.py ttl --cron …`, the longest gap in the
  holder's own schedule). A holder that misses two passes in a row has lost the lease, so a session
  that dies, or a laptop that sleeps, frees it without anyone stepping in.
* **Claim** (`architect_pass_lease_claim(workspace, holder, ttl_seconds)`), at session start and
  at the top of every scheduled pass:
  * no row, a released row, or one whose `heartbeat_at + ttl` has passed → the caller takes it
    (`acquired_at = heartbeat_at = now()`);
  * the caller already holds it → heartbeat renewed, TTL updated;
  * another live holder → unchanged.
  The function always returns the row as it stands, with `held = (holder = caller)`. It runs in one
  statement under a row lock (`insert … on conflict do update … where`), so two sessions racing
  for a free lease cannot both win.
* **Release** (`architect_pass_lease_release(workspace, holder)`) at handover: it sets
  `released_at` only when the caller is the holder. The next claim from any session takes the
  lease at once.
* The holder id is `<seat>@<host>#<random>`: readable in the interactive-only line, and distinct
  for two sessions on the same seat and box.

## The contract the migration copies

Additive only. The workgroup's schema migration and any SQL twin it keeps carry the same text.
`SECURITY DEFINER` lets the architect's read-only query role run the two functions. They are the
only writes it can make, and only to this table.

```sql
create table if not exists ops.architect_pass_lease (
  workspace     text primary key,
  holder        text not null,
  acquired_at   timestamptz not null default now(),
  heartbeat_at  timestamptz not null default now(),
  ttl           interval not null,
  released_at   timestamptz
);
alter table ops.architect_pass_lease enable row level security;

create or replace function ops.architect_pass_lease_claim(
  p_workspace text, p_holder text, p_ttl_seconds integer)
returns table (holder text, acquired_at timestamptz, heartbeat_at timestamptz,
               expires_at timestamptz, held boolean)
language plpgsql security definer set search_path = ops, pg_temp as $$
#variable_conflict use_column
begin
  if p_ttl_seconds is null or p_ttl_seconds < 60 or p_ttl_seconds > 172800 then
    raise exception 'ttl_seconds must be between 60 and 172800';
  end if;
  insert into ops.architect_pass_lease as l (workspace, holder, ttl)
  values (p_workspace, p_holder, make_interval(secs => p_ttl_seconds))
  on conflict (workspace) do update
    set holder       = excluded.holder,
        acquired_at  = case when l.holder = excluded.holder and l.released_at is null
                            then l.acquired_at else now() end,
        heartbeat_at = now(),
        ttl          = excluded.ttl,
        released_at  = null
    where l.holder = excluded.holder
       or l.released_at is not null
       or l.heartbeat_at + l.ttl < now();
  return query
    select l.holder, l.acquired_at, l.heartbeat_at, l.heartbeat_at + l.ttl, l.holder = p_holder
    from ops.architect_pass_lease l where l.workspace = p_workspace;
end $$;

create or replace function ops.architect_pass_lease_release(p_workspace text, p_holder text)
returns boolean
language sql security definer set search_path = ops, pg_temp as $$
  update ops.architect_pass_lease set released_at = now()
  where workspace = p_workspace and holder = p_holder and released_at is null
  returning true;
$$;

revoke all on function ops.architect_pass_lease_claim(text, text, integer) from public;
revoke all on function ops.architect_pass_lease_release(text, text) from public;
-- grant execute on both to the architect's read-only query role (the migration names it).
```

## Before the migration lands

`scripts/pass_lease.py verdict` reads an undefined-function or undefined-table error as `lease not
deployed`. The session then schedules exactly as it did before the lease existed, and says so in its
announcement. A read-only-transaction refusal or a permission denial means the lease exists but the
query path cannot claim it: that is `lease refused`, treated as interactive only, so a grant or
transaction-mode gap never silently turns the lease off. The migration PR must run the claim through
the architect's real query path. A response it cannot read at all is `lease unreadable`, which is
treated as interactive only. A session that might hold the lease never
assumes it does.
