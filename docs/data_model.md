# Data model — Section B skill taxonomy (final Sprint 3–4 run, 2026-11-18)

Files behind each table: `data/processed/sprint3_batch3s_2026-11-18/` (see `FINAL_RUN.json`). Supabase is not yet
reloaded with this model (drop/reload needs confirmation).

```mermaid
erDiagram
    POSTINGS ||--o{ SKILL_STATEMENTS : "has"
    SKILL_STATEMENTS }o--|| ENTITY_RESOLUTION : "raw skill_key"
    ENTITY_RESOLUTION }o--|| SKILLS : "canonical_skill_id"
    SKILLS ||--o{ REFERENCE_LINKS : "linked to ESCO / O*NET / Lightcast"
    SKILLS ||--o| TOPIC_MEMBERSHIP : "member of (or noise)"
    TOPIC_MEMBERSHIP }o--|| TOPICS : "topic_id"
    TOPICS }o--|| HIERARCHY : "L2 -> L3 -> L4"
    SKILLS ||--o{ SKILL_RELATIONS : "source"
    SKILLS ||--o{ SKILL_RELATIONS : "target"
    TOPICS ||--o{ TASK_SKILL_MAP : "Sprint 5 join (placeholder)"

    POSTINGS {
        string posting_id PK "li_<id>"
        string sector "AI/Data | IT | Legal"
        string role_group
        string text_masked "contacts masked; local only"
    }
    SKILL_STATEMENTS {
        string statement_id PK "posting_id:skill:n"
        string posting_id FK
        string skill "as extracted (never overwritten)"
        string evidence "quote from the posting"
        string skill_key "trimmed lowercase"
        string model "claude-sonnet-5-5"
        string prompt_version "skill_extraction_v9a"
    }
    ENTITY_RESOLUTION {
        string raw_name PK "skill_key"
        string alias_canonical "after rules R1-R4"
        string canonical_name
        string canonical_skill_id FK
        string method "self | exact_norm | llm_same | held_for_review"
        string llm_verdict
        string stated_meaning
    }
    SKILLS {
        string canonical_skill_id PK "SK + sha1(name)[:10], stable"
        string skill_key "canonical name"
        string display_label
        int mention_count
        int posting_count
        string branch "Cross-sector | Sector tree"
    }
    REFERENCE_LINKS {
        string canonical_skill_id FK
        string verdict "known_skill | trait | new_candidate"
        string source "ESCO | O*NET | Lightcast (private)"
        string ref_id
        string match "exact | normalised | meaning"
        float score
    }
    TOPICS {
        string topic_id PK "T0123"
        string name "claude-sonnet-5-5 or reviewed rename"
        string flag "ok | vague | mixed | not_a_skill"
        int n_members
        bool is_transversal
    }
    TOPIC_MEMBERSHIP {
        string canonical_skill_id FK
        string topic_id FK
    }
    HIERARCHY {
        string topic_id FK
        string L2 "80 groups"
        string L3 "25 groups"
        string L4 "8 top groups"
    }
    SKILL_RELATIONS {
        string source_skill_id FK
        string target_skill_id FK "skill, or topic / hierarchy id for is_a"
        string relation_type "same_as | product_of | related_to | is_a"
        float score
        string sector
        string evidence_source
    }
    TASK_SKILL_MAP {
        string task_id "Section A (course data contract, TBD)"
        string topic_id FK
        float weight
        string evidence "supporting postings"
    }
```

## Integration rules
- **Raw statements are never overwritten.** Every cleaning step (aliases R1–R4, entity resolution, reviews) is a
  separate mapping table; the extracted `skill` and `evidence` stay as they came from the model.
- **Stable skill IDs.** `canonical_skill_id` = `SK` + first 10 hex of sha1(canonical name). Same name → same ID across
  reruns; a merge changes only the mapping in `entity_resolution`, never an existing ID.
- **Sprint 5 joins at topic level.** Section A tasks map to `topic_id` (and through it to L2–L4), not to single
  skills, so small skill-level changes do not break the task–skill map. `TASK_SKILL_MAP` is a placeholder until the
  course data contract fixes Section A's task IDs.
- Lightcast names stay private (never in public outputs); only `skill_name` is read.
- Posting text and contacts stay local; shared files carry IDs, skill names and short evidence only.
