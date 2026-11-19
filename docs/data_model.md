# Data model — Section B skill taxonomy (final, 2026-11-18)

Source of every table: the final run `data/processed/sprint3_batch3s_2026-11-18/` (pointer `FINAL_RUN.json`;
final layout `sprint4_er_final/`). This file is the schema for the Supabase reload (`sql/schema_v2.sql` will be written
from it). Row counts are those of the final run.

```mermaid
erDiagram
    POSTINGS ||--o{ SKILL_STATEMENTS : "has"
    SKILL_STATEMENTS }o--|| SKILLS : "canonical_skill_id"
    ENTITY_RESOLUTION }o--|| SKILLS : "raw name -> canonical_skill_id"
    SKILLS ||--o{ REFERENCE_LINKS : "ESCO / O*NET"
    SKILLS ||--o{ TOPIC_MEMBERSHIP : "member of"
    TOPICS ||--o{ TOPIC_MEMBERSHIP : "has members"
    TOPICS ||--|| HIERARCHY : "L2 / L3 / L4"
    TOPICS }o--o| TOPICS : "parent_family (vendor sub-family)"
    SKILLS ||--o{ SKILL_RELATIONS : "source"
    SKILLS ||--o{ SKILL_RELATIONS : "target"
    TASKS ||--o{ TASK_TOPIC_MAP : "task side (O*NET now, Section A later)"
    TOPICS ||--o{ TASK_TOPIC_MAP : "Sprint 5 join at topic level"

    POSTINGS {
        text posting_id PK "li_<id> (2,000)"
        text sector "AI/Data | IT | Legal"
        text role_group "13 groups (batch3s sample)"
        text task_role_group "contracts -> compliance (task map)"
        text title "job title (no company, no text)"
        text source "kaggle_linkedin_2024"
    }
    SKILL_STATEMENTS {
        text statement_id PK "posting_id:skill:n (39,821)"
        text posting_id FK
        text skill "as extracted; never overwritten"
        text evidence_masked "quote; contacts masked (hide_contacts)"
        text skill_type "skill | knowledge | tool (extraction)"
        text skill_key "trimmed lowercase"
        text canonical_skill_id FK
        text model "claude-sonnet-5-5"
        text prompt_version "skill_extraction_v9a"
    }
    SKILLS {
        text canonical_skill_id PK "SK + sha1(name)[:10] (10,954)"
        text skill_key "canonical name"
        text display_label
        int mention_count
        int posting_count
        text kind "tool | concept (extraction majority)"
        text tree "Concept | Tools | Noise"
        bool cross_sector "library-3s"
    }
    ENTITY_RESOLUTION {
        text raw_name PK "raw skill_key (12,053)"
        text alias_rules "R1-R4"
        text alias_canonical
        text canonical_skill_id FK
        text method "self | exact_norm | llm_same | held_for_review"
        text er_group
        text llm_verdict
        text stated_meaning
    }
    REFERENCE_LINKS {
        text canonical_skill_id FK
        text verdict "known_skill | trait | new_candidate"
        text source "ESCO skill/knowledge/attitude | O*NET ..."
        text ref_label
        text ref_id
        text match "exact | normalised | meaning | none"
        real score
    }
    TOPICS {
        text topic_id PK "T0123 concept / T2xxxx tool node (481)"
        text name
        text node "concept topic | tools family"
        text route "vendor family | Lightcast sub-category | ESCO group | O*NET category | other tools"
        text flag "ok | vague | mixed | not_a_skill | vendor | bucket"
        int n_members
        text parent_family FK "vendor sub-family -> parent"
    }
    TOPIC_MEMBERSHIP {
        text canonical_skill_id FK
        text topic_id FK
        bool low_confidence "true = noise display topic only"
    }
    HIERARCHY {
        text topic_id PK
        text L2 "concept: 80 groups | Tools: route"
        text L3 "concept: 25 groups | Tools: parent family"
        text L4 "concept: 8 groups | Tools"
        bool is_transversal
    }
    SKILL_RELATIONS {
        text source_skill_id FK
        text target_id "skill id, or topic / hierarchy id for is_a"
        text relation_type "same_as | product_of | related_to | is_a"
        real score
        text sector
        text evidence_source
        text status "draft (decisions open)"
    }
    TASKS {
        text task_id PK "onet:<id> | section_a:<id>"
        text task_text
        text source "onet | section_a"
        text role_or_occupation
        text sector
    }
    TASK_TOPIC_MAP {
        text task_id FK
        text topic_id FK
        real score "sim, role_prior, onet_prior, role_spec kept"
    }
```

## Tables, sources and counts
| table | source file(s) | rows |
|---|---|---|
| postings | `data/batch/batch3s_2000_ids.csv` + title from `batch3s_2000.csv` (no company, no description) | 2,000 |
| skill_statements | `typed_…_batch3s_v9a.csv` + `prepared_mentions.csv` (skill_key) + `canonical_er/aliases.csv` (→ id) | 39,821 |
| skills | `canonical_er/unique_skills.csv` + `sprint4_er_final/skill_membership.csv` / `noise_display.csv` (tree) | 10,954 |
| entity_resolution | `canonical_er/entity_resolution.csv` | 12,053 |
| reference_links | `canonical_er/skill_links.csv` (ESCO + O\*NET only) | 10,954 |
| topics | `sprint4_er_final/topic_names.csv` (+ route) | 481 |
| topic_membership | `skill_membership.csv` (+ noise display topics, `low_confidence = true`) | 9,240 + 911 |
| hierarchy | `sprint4_er_final/hierarchy.csv` (concept) + tool nodes from `skill_membership.csv` | 481 |
| skill_relations | `relations_draft/skill_relations_draft.csv` + `product_of_llm.csv` (status `draft`) | ~24,000 |
| tasks, task_topic_map | `tasks/tasks.csv`, `tasks/task_topic_map.csv` | 352, 3,520 (optional now) |

## Integration rules
- **Raw statements are never overwritten.** Aliases, entity resolution and reviews are mapping tables; `skill` and
  the evidence stay as extracted (evidence stored with contacts masked).
- **Stable skill IDs.** `canonical_skill_id` = `SK` + first 10 hex of sha1(canonical name). A merge changes only the
  `entity_resolution` mapping, never an existing ID.
- **Sprint 5 joins at topic level.** Tasks (O\*NET now; Section A later, same `tasks` columns with `source =
  section_a`) map to `topic_id` via `task_topic_map`.
- **Not in the database:** Lightcast names and sub-category labels (private), posting descriptions, company names,
  recruiter contacts. Tool nodes from the Lightcast route keep their LLM names; their Lightcast label is not stored.
- Noise display topics are flagged `low_confidence` and never used in metrics or joins.
