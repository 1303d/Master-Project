-- Section B skill taxonomy, schema v2 (final run 2026-11-18). Source of truth: docs/data_model.md.
-- Old v1 tables live in schema archive_v1 (moved, not dropped). Loaded by scripts/load_supabase_v2.py.
-- RLS is enabled on every table with no policies: no anon / authenticated API access; the DB URL (service role)
-- bypasses RLS. Add read policies only when a public API is needed.

create table postings (
    posting_id      text primary key,
    sector          text not null,
    role_group      text not null,
    task_role_group text not null,
    title           text,
    source          text not null
);

create table skills (
    canonical_skill_id text primary key,
    skill_key          text not null unique,
    display_label      text not null,
    mention_count      int  not null,
    posting_count      int  not null,
    kind               text not null check (kind in ('tool', 'concept')),
    tree               text not null check (tree in ('Concept', 'Tools', 'Noise')),
    cross_sector       boolean not null
);

create table skill_statements (
    statement_id       text primary key,
    posting_id         text not null references postings,
    skill              text not null,
    evidence_masked    text,
    skill_type         text,
    skill_key          text not null,
    canonical_skill_id text not null references skills,
    model              text not null,
    prompt_version     text not null
);
create index on skill_statements (canonical_skill_id);
create index on skill_statements (posting_id);

create table entity_resolution (
    raw_name           text primary key,
    alias_rules        text,
    alias_canonical    text not null,
    canonical_skill_id text not null references skills,
    method             text not null,
    er_group           text,
    llm_verdict        text,
    stated_meaning     text
);

create table reference_links (
    canonical_skill_id text not null references skills,
    verdict            text not null,
    source             text,
    ref_label          text,
    ref_id             text,
    match              text,
    score              real,
    primary key (canonical_skill_id, source)
);

create table topics (
    topic_id      text primary key,
    name          text not null,
    node          text not null check (node in ('concept topic', 'tools family')),
    route         text,
    flag          text,
    n_members     int  not null,
    parent_family text references topics
);

create table topic_membership (
    canonical_skill_id text not null references skills,
    topic_id           text not null references topics,
    low_confidence     boolean not null default false,
    primary key (canonical_skill_id, topic_id)
);
create index on topic_membership (topic_id);

create table hierarchy (
    topic_id       text primary key references topics,
    l2             text not null,
    l3             text not null,
    l4             text not null,
    is_transversal boolean
);

create table skill_relations (
    source_skill_id text not null,   -- skill id; for same_as the merged-away name's id; for is_a also topic ids
    target_id       text not null,   -- skill id, or topic / hierarchy id for is_a
    relation_type   text not null check (relation_type in ('same_as', 'product_of', 'related_to', 'is_a')),
    score           real,
    sector          text not null default '',
    evidence_source text,
    status          text not null default 'draft',
    primary key (source_skill_id, target_id, relation_type, sector)
);
create index on skill_relations (relation_type, source_skill_id);

alter table postings          enable row level security;
alter table skills            enable row level security;
alter table skill_statements  enable row level security;
alter table entity_resolution enable row level security;
alter table reference_links   enable row level security;
alter table topics            enable row level security;
alter table topic_membership  enable row level security;
alter table hierarchy         enable row level security;
alter table skill_relations   enable row level security;
