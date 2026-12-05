-- App state, core (write-side plan section 3). Postgres-compatible subset; the runner swaps {TS} only
-- (SQLite: text ISO-8601 UTC; Postgres: timestamptz). Text IDs made by the API; enumerations as checks.
create table orgs (
    org_id      text primary key,
    name        text not null,
    provenance  text not null check (provenance in ('sample', 'real')),
    created_at  {TS} not null
);

create table users (
    user_id       text primary key,
    org_id        text not null references orgs,
    display_name  text not null,
    email         text,
    provenance    text not null check (provenance in ('sample', 'real')),
    created_at    {TS} not null
);

create table user_roles (
    user_id  text not null references users,
    role     text not null check (role in ('hiring_manager', 'hr', 'ta', 'admin')),
    primary key (user_id, role)
);
