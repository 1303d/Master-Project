const NEWS_SNAPSHOT_AT = 'Nov 2026';

const NEWS = [
  { tag: 'New role', title: "Forward deployed engineers arrived in 2026 to help deliver on AI's promises", note: 'Channel Dive', url: 'https://www.channeldive.com/news/forward-deployed-engineers-arrived-in-2026-to-help-deliver-on-ai-promises/875136/' },
  { tag: 'Market', title: 'AI startup hiring snapshot: 6,481 open roles, half at four companies', note: 'DEV Community · 16 Nov 2026', url: 'https://dev.to/cleanrows/ai-startup-hiring-snapshot-16-november-2026-6481-open-roles-half-at-four-companies-4a7e' },
  { tag: 'Talent', title: 'Skills-Based Hiring Reshapes Talent Acquisition Strategies', note: 'Hunt Scanlon · 12 Nov 2026', url: 'https://huntscanlon.com/skills-based-hiring-reshapes-talent-acquisition-strategies/' },
  { tag: 'HR tech', title: 'Employers Rethink Skills Validation as AI Reshapes Jobs', note: 'SHRM · 12 Nov 2026', url: 'https://www.shrm.org/topics-tools/news/technology/employers-rethink-skills-validation-as-ai-reshapes-jobs' },
  { tag: 'Recruiting', title: 'AI Is Reshaping Recruiter Skills and Training', note: 'SHRM · 5 Nov 2026', url: 'https://www.shrm.org/mena/topics-tools/news/talent-acquisition/ai-reshaping-recruiter-skills-training' },
  { tag: 'TA', title: "Job candidates' AI usage is obscuring their viability, report finds", note: 'HR Dive · 19 Nov 2026', url: 'https://www.hrdive.com/news/job-candidates-ai-usage-is-obscuring-their-viability-report-finds/875232/' }
];
const USERS = [
  { email: 'maya@nwh.com', password: 'demo', name: 'Maya Chen', role: 'HM', title: 'Hiring Manager · Data Platform', home: 'hm.html' },
  { email: 'ana@nwh.com',  password: 'demo', name: 'Ana D.',    role: 'HR', title: 'HR Partner',                     home: 'hr.html' }
];



const SAMPLE_ROLES = [
  { id: 'RS-1039', title: 'Data Analyst', owner: 'Maya Chen', status: 'Approved', updated: '2 Dec',
    route: 'External', sent: '1 Dec', reviewed: '2 Dec',
    offer: { loc: 'Boston, MA', type: 'Hybrid', min: '$85,000', max: '$105,000' },
    reqs: { experience: '3–5 years', education: "Bachelor's or equivalent experience", items: [
      { id: 'DA_T1', kind: 'task', label: 'Build dashboards and reports for business teams', tag: 'Core', source: 'market' },
      { id: 'DA_T2', kind: 'task', label: 'Clean and prepare data for analysis', tag: 'Core', source: 'market' },
      { id: 'DA_T3', kind: 'task', label: 'Explain trends and findings to stakeholders', tag: 'Core', source: 'market' },
      { id: 'DA_T4', kind: 'task', label: 'Run ad-hoc analyses for leadership', tag: 'Optional', source: 'market' },
      { id: 'DA_S1', kind: 'tool', label: 'SQL', tag: 'Core', source: 'market', n: 151, N: 180 },
      { id: 'DA_S2', kind: 'tool', label: 'Excel', tag: 'Core', source: 'market', n: 122, N: 180 },
      { id: 'DA_S3', kind: 'tool', label: 'Tableau', tag: 'Core', source: 'market', n: 97, N: 180 },
      { id: 'DA_S4', kind: 'tool', label: 'Python', tag: 'Optional', source: 'market', n: 70, N: 180 },
      { id: 'DA_S5', kind: 'concept', label: 'Statistics', tag: 'Optional', source: 'market', n: 63, N: 180 },
      { id: 'DA_S6', kind: 'soft', label: 'Communication', tag: 'Optional', source: 'market', n: 88, N: 180 }
    ] } },
  { id: 'RS-1036', title: 'BI Developer', owner: 'Maya Chen', status: 'Changes requested', updated: '1 Dec',
    hrNote: 'Please pick an experience level, and say whether Power BI is core or optional.' }
];


const TITLE_TO_ROLE = [
  { title_norm: 'data engineer', sector: 'AI/Data', role_group: 'data engineer', n_postings: 210 }
];

const ROLE_SKILLS = [
  { canonical_skill_id: 'SK_S01', display_label: 'Python',           kind: 'tool',    n_postings: 141, n_role_postings: 210 },
  { canonical_skill_id: 'SK_S02', display_label: 'SQL',              kind: 'tool',    n_postings: 149, n_role_postings: 210 },
  { canonical_skill_id: 'SK_S03', display_label: 'Apache Spark',     kind: 'tool',    n_postings: 98,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S04', display_label: 'AWS',              kind: 'tool',    n_postings: 92,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S05', display_label: 'Apache Airflow',   kind: 'tool',    n_postings: 71,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S06', display_label: 'Snowflake',        kind: 'tool',    n_postings: 63,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S07', display_label: 'Kafka',            kind: 'tool',    n_postings: 52,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S08', display_label: 'dbt',              kind: 'tool',    n_postings: 41,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S09', display_label: 'Data pipelines',   kind: 'concept', n_postings: 132, n_role_postings: 210 },
  { canonical_skill_id: 'SK_S10', display_label: 'ETL',              kind: 'concept', n_postings: 118, n_role_postings: 210 },
  { canonical_skill_id: 'SK_S11', display_label: 'Data modeling',    kind: 'concept', n_postings: 96,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S12', display_label: 'Data warehousing', kind: 'concept', n_postings: 88,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S13', display_label: 'Data quality',     kind: 'concept', n_postings: 61,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S14', display_label: 'Streaming data',   kind: 'concept', n_postings: 44,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S15', display_label: 'Communication',    kind: 'concept', n_postings: 104, n_role_postings: 210 },
  { canonical_skill_id: 'SK_S16', display_label: 'Collaboration',    kind: 'concept', n_postings: 87,  n_role_postings: 210 },
  { canonical_skill_id: 'SK_S17', display_label: 'Problem solving',  kind: 'concept', n_postings: 66,  n_role_postings: 210 }
].map((s) => ({ ...s, share: s.n_postings / s.n_role_postings }));

const GENERIC_SKILLS = ['Communication', 'Collaboration', 'Problem solving'];

const ROLE_TASKS = [
  { task_id: 'T_S01', task_text: 'Design and build pipelines that move data from source systems into the warehouse', score: 0.82 },
  { task_id: 'T_S02', task_text: 'Develop and maintain data models for analytics and reporting', score: 0.78 },
  { task_id: 'T_S03', task_text: 'Monitor data quality and fix pipeline failures', score: 0.74 },
  { task_id: 'T_S04', task_text: 'Optimise query and storage performance in the warehouse', score: 0.69 },
  { task_id: 'T_S05', task_text: 'Work with analysts and data scientists to define data needs', score: 0.63 },
  { task_id: 'T_S06', task_text: 'Document data sources, lineage and access rules', score: 0.55 }
];

// Sample phrases written for the demo, shaped like v_skill_evidence (canonical_skill_id, snippet).
const SKILL_EVIDENCE = [
  { canonical_skill_id: 'SK_S03', snippet: 'Build and tune batch jobs in Apache Spark that process several terabytes a day for [company] analytics.' },
  { canonical_skill_id: 'SK_S03', snippet: 'Hands-on experience with Spark or a similar distributed processing engine.' },
  { canonical_skill_id: 'SK_S05', snippet: 'Own the orchestration layer: write and maintain Airflow DAGs for the daily loads.' },
  { canonical_skill_id: 'SK_S09', snippet: 'Design reliable data pipelines from product databases into the warehouse.' },
  { canonical_skill_id: 'SK_S11', snippet: 'Model data for analytics using dimensional modelling (star schemas).' }
];