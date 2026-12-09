-- Drafts and the status flow (write-side plan sections 4-5). role_id / iwa_id / skill_id point into the read side
-- (another store): not foreign keys; the API validates them against the pinned taxonomy_version.
create table requisitions (
    req_id            text primary key,
    org_id            text not null references orgs,
    owner_user_id     text not null references users,
    title             text not null check (length(title) between 1 and 200),
    role_id           text not null,
    seniority         text not null,
    taxonomy_version  text not null,
    status            text not null check (status in ('Draft', 'With HR', 'Approved', 'Sent to TA', 'Posted',
                                                      'Filled internally')),
    row_version       integer not null default 1,
    provenance        text not null check (provenance in ('user', 'sample')),
    created_at        {TS} not null,
    updated_at        {TS} not null
);
create index requisitions_org on requisitions (org_id);

create table requisition_items (
    item_id   text primary key,
    req_id    text not null references requisitions on delete cascade,
    kind      text not null check (kind in ('task', 'skill')),
    ref_id    text not null,
    source    text not null check (source in ('posting_data', 'company_standard', 'added_by_user')),
    section   text check (section is null or section in ('needed_for_tasks', 'common_for_role', 'company_standard',
                                                         'added_by_user')),
    reason    text check (reason is null or length(reason) <= 300),
    position  integer not null,
    unique (req_id, kind, ref_id)
);

-- Append-only: the API has no update or delete for this table. seq = 1, 2, ... per requisition (order of moves).
create table requisition_status_log (
    log_id       text primary key,
    req_id       text not null references requisitions,
    seq          integer not null,
    from_status  text not null,
    to_status    text not null,
    by_user_id   text not null references users,
    note         text check (note is null or length(note) <= 500),
    at           {TS} not null,
    unique (req_id, seq)
);
