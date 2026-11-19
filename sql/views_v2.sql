-- JD-builder views on schema v2 (public). Documented in docs/for_priyanka.md.
-- security_invoker: the caller's rights and RLS apply (no anon access while RLS has no policies).

-- 1. Role normalisation: job title -> role group (most common role for each normalised title), with n postings.
create view v_title_to_role with (security_invoker = true) as
select title_norm, sector, role_group, task_role_group, n_postings
from (
    select lower(regexp_replace(trim(title), '\s+', ' ', 'g')) as title_norm, sector, role_group, task_role_group,
           count(*) as n_postings,
           row_number() over (partition by lower(regexp_replace(trim(title), '\s+', ' ', 'g'))
                              order by count(*) desc, role_group) as rn
    from postings where title is not null and title <> ''
    group by 1, 2, 3, 4
) t
where rn = 1;

-- 2. Per-role skill frequency with n: postings of the role that ask for the skill.
create view v_role_skill_frequency with (security_invoker = true) as
with role_n as (select sector, role_group, count(*) as n_role_postings from postings group by 1, 2),
     ps as (select distinct p.sector, p.role_group, s.posting_id, s.canonical_skill_id
            from skill_statements s join postings p using (posting_id))
select ps.sector, ps.role_group, ps.canonical_skill_id, k.display_label, k.kind, k.tree, k.cross_sector,
       count(*) as n_postings, r.n_role_postings,
       round(count(*)::numeric / r.n_role_postings, 4) as share
from ps join role_n r using (sector, role_group) join skills k using (canonical_skill_id)
group by ps.sector, ps.role_group, ps.canonical_skill_id, k.display_label, k.kind, k.tree, k.cross_sector, r.n_role_postings;

-- 3. Evidence snippets: contacts masked and company names removed at load time; one row per statement.
create view v_skill_evidence with (security_invoker = true) as
select s.canonical_skill_id, k.display_label, p.sector, p.role_group, s.posting_id,
       left(s.evidence_masked, 240) as snippet
from skill_statements s join skills k using (canonical_skill_id) join postings p using (posting_id)
where coalesce(s.evidence_masked, '') <> '';

-- 4. related_to suggestions: at most 5 per skill and sector (guard: one hop, same sector), best score first.
create view v_related_suggestions with (security_invoker = true) as
select source_skill_id, source_label, sector, target_skill_id, target_label, score, rank
from (
    select r.source_skill_id, a.display_label as source_label, r.sector, r.target_id as target_skill_id,
           b.display_label as target_label, r.score,
           row_number() over (partition by r.source_skill_id, r.sector order by r.score desc, b.display_label) as rank
    from skill_relations r
    join skills a on a.canonical_skill_id = r.source_skill_id
    join skills b on b.canonical_skill_id = r.target_id
    where r.relation_type = 'related_to'
) t
where rank <= 5;

-- 5. Vendor families with their member tools (sub-families point to their parent).
create view v_vendor_families with (security_invoker = true) as
select f.topic_id as family_id, f.name as family_name, f.parent_family as parent_family_id,
       pf.name as parent_family_name, m.canonical_skill_id, k.display_label, k.mention_count
from topics f
left join topics pf on pf.topic_id = f.parent_family
join topic_membership m on m.topic_id = f.topic_id
join skills k using (canonical_skill_id)
where f.route = 'vendor family';
