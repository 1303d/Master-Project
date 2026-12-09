-- Sample engagement data (write-side plan section 8).
-- TODO(privacy-Q2): meaning of "engagement" is open -> only aggregate job-posting metrics per requisition; no
-- employee-level or person-linked engagement data.
create table engagement_metrics (
    req_id      text not null references requisitions,
    metric      text not null check (metric in ('posting_views', 'applications_started', 'applications_submitted')),
    period      date not null,
    value       numeric not null check (value >= 0),
    provenance  text not null check (provenance = 'sample'),
    primary key (req_id, metric, period)
);
