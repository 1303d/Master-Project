-- Sample people, recognition, consent, intro requests (write-side plan sections 6-7).
-- TODO(privacy-Q1): real recognition data not approved -> provenance is 'sample' only (check), and no message column.
create table people (
    person_ref       text primary key,
    org_id           text not null references orgs,
    display_name     text not null,
    current_role_id  text,
    provenance       text not null check (provenance = 'sample')
);

create table recognition_events (
    event_id    text primary key,
    person_ref  text not null references people,
    skill_id    text,
    iwa_id      text,
    awarded_at  date not null,
    provenance  text not null check (provenance = 'sample'),
    check (skill_id is not null or iwa_id is not null)
);
create index recognition_events_person on recognition_events (person_ref);

-- TODO(privacy-Q3): name_visible_to_hm consent is scoped to ONE requisition (req_id set); recognition_visible_to_hr
-- is per person (req_id null). Active = withdrawn_at is null.
create table consent (
    consent_id    text primary key,
    person_ref    text not null references people,
    scope         text not null check (scope in ('recognition_visible_to_hr', 'name_visible_to_hm')),
    req_id        text references requisitions,
    given_at      {TS} not null,
    withdrawn_at  {TS},
    source        text not null check (source in ('sample_seed', 'person', 'simulated_person')),
    check (scope <> 'name_visible_to_hm' or req_id is not null)
);
create index consent_person on consent (person_ref);

-- Stable "Candidate X" labels per requisition; the client never sees person_ref.
create table candidate_labels (
    req_id      text not null references requisitions,
    label       text not null check (label like 'Candidate _'),
    person_ref  text not null references people,
    created_at  {TS} not null,
    primary key (req_id, label),
    unique (req_id, person_ref)
);

create table intro_requests (
    intro_id      text primary key,
    req_id        text not null references requisitions,
    person_ref    text not null references people,
    requested_by  text not null references users,
    status        text not null check (status in ('requested', 'consented', 'declined', 'withdrawn', 'expired')),
    created_at    {TS} not null,
    decided_at    {TS},
    expires_at    {TS} not null
);
create unique index intro_requests_one_open on intro_requests (req_id, person_ref) where status = 'requested';
