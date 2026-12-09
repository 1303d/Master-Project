-- API v1.1.0 (2026-12-05). Company standard list per org, and the user's own note on a draft item.
-- org_standard_skills: the org's current list (admin edits it with PUT /org/standards). A new draft copies the list
-- into its items (source and section company_standard), so later edits apply to new drafts only.
-- skill_id points into the read side (another store): not a foreign key; the API validates it.
create table org_standard_skills (
    org_id      text not null references orgs,
    skill_id    text not null,
    position    integer not null,
    updated_by  text references users,
    updated_at  {TS} not null,
    primary key (org_id, skill_id)
);

-- requisition_items.reason is now built by the API from fixed templates (app/reasons.py);
-- the text the user sends as "reason" is kept here and returned as user_note.
alter table requisition_items add column user_note text check (user_note is null or length(user_note) <= 300);
