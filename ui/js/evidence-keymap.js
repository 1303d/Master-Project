// Re-keys Priyanka's synthetic recognition data (evidence-data.js, unchanged) to the real API ids of the Data Engineer
// role (decision D4). Loaded right after evidence-data.js; rewrites PEOPLE[].ev and CAND_MSGS keys in place, so the
// rest of the UI only ever sees real ids. Ids only: no task wording from postings, no Lightcast names.
//
// Skills: one-to-one, checked against the live catalogue (GET /skills?q=).
// Tasks: her tasks are finer than the API's task groups (O*NET activities), so each was annotated against the 6
//   displayed groups by what its messages' `hit` spans describe. Needs Priyanka's check (docs/ui_integration_notes.md).
//   T_S01 build pipelines into the warehouse   -> 4.A.3.b.2.f (develop operational or technical procedures; its
//                                                 example tasks are about developing data pipelines)
//   T_S02 data models (her built-in task gap)  -> 4.A.2.b.2.f (design databases): still a gap, nobody shows it
//   T_S03 monitor data quality, fix failures   -> 4.A.3.b.6.h (maintain operational records; its example tasks are
//                                                 about the health of data connections and pipelines)
// Built-in gaps on the real page: task group 4.A.2.b.2.f and skill data modeling (SK2c41d2440c); her ETL gap is not
// on the real page (ETL is only in the catalogue). Checked by scripts/check_sample_evidence.py.
const EVIDENCE_KEYMAP = {
  T_S01: '4.A.3.b.2.f', T_S02: '4.A.2.b.2.f', T_S03: '4.A.3.b.6.h',
  SK_S01: 'SK4235227b51',   // Python
  SK_S02: 'SKdb1dfd45b1',   // SQL
  SK_S03: 'SK7187dadeaa',   // Spark
  SK_S04: 'SK55357933a7',   // AWS
  SK_S05: 'SKd6e3849969',   // Airflow (catalogue only: "Added by you")
  SK_S06: 'SKb0c5516f28',   // Snowflake
  SK_S07: 'SK16e27402a1',   // Kafka (catalogue only)
  SK_S08: 'SK2a07432b1b',   // dbt
  SK_S09: 'SK95bf1454de',   // data pipelines
  SK_S10: 'SKcd22d001e3',   // ETL (catalogue only)
  SK_S11: 'SK2c41d2440c',   // data modeling (the new built-in skill gap)
  SK_S12: 'SK1d006111f1',   // data warehousing
  SK_S13: 'SK9bf6bed9f8',   // data quality (catalogue only)
  SK_S15: 'SK60c58ad2ef',   // communication
  SK_S16: 'SKefac6f62c3'    // collaboration
  // SK_S14 streaming data, SK_S17 problem solving: no clean match; unused in her evidence.
};

(function rekey() {
  const key = (id) => EVIDENCE_KEYMAP[id] || id;
  const remap = (obj) => Object.fromEntries(Object.entries(obj).map(([k, v]) => [key(k), v]));
  PEOPLE.forEach((p) => { p.ev = remap(p.ev); });
  Object.keys(CAND_MSGS).forEach((pid) => { CAND_MSGS[pid] = remap(CAND_MSGS[pid]); });
})();
