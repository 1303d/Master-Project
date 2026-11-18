-- Versioned taxonomy tables (Sprint 4 review, 2026-11-06). Loaded by src/load_sprint4_taxonomy.py.
-- They sit next to the Sprint 3 tables (topics, skill_topics, ...), which are never changed by this load.
-- Every row carries taxonomy_version (e.g. 'sprint4_v1'); a reload replaces only its own version.

create table if not exists taxonomy_topics (
  taxonomy_version text not null,
  topic_id         text not null,                  -- T0001 ...
  name             text,
  description      text,                           -- gpt-oss-120b one-line reason (AI-generated)
  size             int  not null,                  -- assigned members after the review
  centroid         extensions.vector(384),         -- normalised mean of the assigned members
  in_hierarchy     boolean not null,
  is_transversal   boolean not null default false, -- in the Cross-sector Skills branch when in_hierarchy
  review_action    text,                           -- decision applied in the review (blank = none)
  primary key (taxonomy_version, topic_id)
);

create table if not exists taxonomy_topic_membership (
  taxonomy_version text not null,
  skill_key        text not null,
  topic_id         text not null,
  state            text not null check (state in ('assigned', 'weak')),
  strength         real,                           -- cosine to the topic centroid
  primary key (taxonomy_version, skill_key, topic_id)
);
create index if not exists taxonomy_topic_membership_topic on taxonomy_topic_membership (taxonomy_version, topic_id);

-- parent-child edges for every level: leaf topic (L1) -> L2 -> L3 -> L4 (top level)
create table if not exists taxonomy_topic_hierarchy (
  taxonomy_version text not null,
  child_id         text not null,
  child_level      text not null check (child_level in ('L1', 'L2', 'L3')),
  child_name       text,
  parent_id        text not null,
  parent_level     text not null check (parent_level in ('L2', 'L3', 'L4')),
  parent_name      text,
  primary key (taxonomy_version, child_id, child_level)
);

-- one row per (skill, original topic) touched by a review decision; nothing is deleted
create table if not exists skill_member_review (
  taxonomy_version    text not null,
  skill_key           text not null,
  skill               text,
  original_topic      text not null,
  decision_source     text,
  status              text not null check (status in ('STAYS', 'MOVE_CONFIRMED', 'DESTINATION_CANDIDATE',
                        'KNOWN_SKILL_OR_TOOL', 'AMBIGUOUS_ACRONYM', 'NOT_A_SKILL_CANDIDATE',
                        'EXTRACTION_ERROR_CANDIDATE', 'MANUAL_REVIEW')),
  target_topic        text,
  needs_posting_check boolean not null,
  note                text,
  seen_in_review      boolean not null,
  membership_state    text,
  n_postings          int,
  posting_ids         text,                        -- '; '-separated posting ids of the skill
  primary key (taxonomy_version, skill_key, original_topic)
);

-- library skills' co-occurrence links to the domain topics (kept when the library became its own branch)
create table if not exists taxonomy_library_links (
  taxonomy_version text not null,
  skill_key        text not null,
  topic_id         text not null,
  n_postings       int,
  lift             real,
  q_value          double precision,
  strength         text,
  primary key (taxonomy_version, skill_key, topic_id)
);

alter table taxonomy_topics           enable row level security;
alter table taxonomy_topic_membership enable row level security;
alter table taxonomy_topic_hierarchy  enable row level security;
alter table skill_member_review       enable row level security;
alter table taxonomy_library_links    enable row level security;
