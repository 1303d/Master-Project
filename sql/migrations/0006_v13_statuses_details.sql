-- API v1.3.0 (2026-12-07): the UI v2 flow (docs/ui_v2_plan.md, part B). Additive: old statuses and moves stay.
-- 1. Two more statuses: 'Changes requested' (HR sends a draft back with a note) and 'Posted internally'
--    (employees only). 0002 wrote the allowed list as a CHECK on requisitions.status, so the check is replaced:
--    Postgres drops and re-adds it; SQLite cannot change a CHECK, so the table is rebuilt (the runner turns foreign
--    keys off for this file and runs foreign_key_check before it commits).
-- 2. requisitions.details: one JSON object (experience, education, route, offer), validated by the API.
-- 3. requisition_items.tag: 'Core' or 'Optional' (the HM's choice; the API fills a default from the section).
-- requires: foreign_keys_off

-- postgres-only begin
alter table requisitions drop constraint if exists requisitions_status_check;
alter table requisitions add constraint requisitions_status_check check (status in ('Draft', 'With HR',
    'Changes requested', 'Approved', 'Sent to TA', 'Posted internally', 'Posted', 'Filled internally'));
alter table requisitions add column details text check (details is null or length(details) <= 4000);
-- postgres-only end

-- sqlite-only begin
create table requisitions_v13 (
    req_id            text primary key,
    org_id            text not null references orgs,
    owner_user_id     text not null references users,
    title             text not null check (length(title) between 1 and 200),
    role_id           text not null,
    seniority         text not null,
    taxonomy_version  text not null,
    status            text not null check (status in ('Draft', 'With HR', 'Changes requested', 'Approved',
                                                      'Sent to TA', 'Posted internally', 'Posted',
                                                      'Filled internally')),
    row_version       integer not null default 1,
    provenance        text not null check (provenance in ('user', 'sample')),
    created_at        {TS} not null,
    updated_at        {TS} not null,
    details           text check (details is null or length(details) <= 4000)
);
insert into requisitions_v13 select req_id, org_id, owner_user_id, title, role_id, seniority, taxonomy_version,
    status, row_version, provenance, created_at, updated_at, null from requisitions;
drop table requisitions;
alter table requisitions_v13 rename to requisitions;
create index requisitions_org on requisitions (org_id);
-- sqlite-only end

alter table requisition_items add column tag text check (tag is null or tag in ('Core', 'Optional'));
