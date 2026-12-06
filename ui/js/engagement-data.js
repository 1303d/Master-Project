// Synthetic engagement for posted roles (no backend source yet: it would come from the job
// board / applicant tracking system). Same numbers for the same role every time.
// Shown only as aggregates, and always labelled "Sample data".

const SKILL_MENTIONS = { SK_S01: 0.71, SK_S02: 0.64, SK_S09: 0.38, SK_S10: 0.18, SK_S03: 0.33, SK_S04: 0.41, SK_S05: 0.22,
  DA_S1: 0.82, DA_S2: 0.69, DA_S3: 0.21 };
const GENDER_MIN = 10;   // fewer self-reported answers than this -> no breakdown is shown

function engagementFor(role) {
  const seed = [...String(role.id)].reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) % 997, 7) % 7;   // any ID (API IDs are UUIDs)
  const inside = role.status === 'Posted internally' || role.status === 'Filled internally';
  const applicants = inside ? 7 + (seed % 3) : 42 + seed * 3;
  const views = inside ? 180 + seed * 12 : 1240 + seed * 85;
  const share = (k) => Math.round(applicants * k);

  // Self-reported and voluntary: not everyone answers.
  const responded = Math.round(applicants * 0.78);
  const gender = [['Women', 0.41], ['Men', 0.49], ['Non-binary', 0.03], ['Prefer not to say', 0.07]]
    .map(([k, s]) => [k, Math.round(responded * s)]);

  const withdrew = inside ? 1 : 4 + (seed % 3);
  const withdrawals = {
    total: withdrew,
    reasons: inside ? [['Stayed in current team', 1]]
      : [['Salary', 2], ['Accepted another offer', withdrew - 3], ['Location / commute', 1]]
  };

  // Applicants per day for the first 14 days, adding up to the total. Busy start, then a tail.
  const shape = [9, 8, 7, 6, 6, 5, 5, 4, 4, 3, 3, 2, 2, 2];
  const unit = applicants / shape.reduce((s, x) => s + x, 0);
  const daily = shape.map((x, i) => Math.max(0, Math.round(x * unit + ((i + seed) % 3) - 1)));
  daily[0] += applicants - daily.reduce((s, x) => s + x, 0);

  const funnel = [['Applied', applicants], ['Screened', Math.round(applicants * 0.45)],
                  ['Interview', Math.round(applicants * 0.14)], ['Offer', 2]];

  const sources = inside ? [['Internal job board', 0.67], ['Referrals', 0.33]]
    : role.postType === 'Both'
      ? [['LinkedIn', 0.48], ['Careers page', 0.22], ['Internal job board', 0.14], ['Job boards', 0.1], ['Referrals', 0.06]]
      : [['LinkedIn', 0.56], ['Careers page', 0.24], ['Job boards', 0.13], ['Referrals', 0.07]];

  const skills = coreItems(getItems(role)).filter((it) => it.kind !== 'task')
    .map((it) => ({ label: it.label, share: SKILL_MENTIONS[it.id] ?? 0.45 }));

  return { inside, applicants, views, responded, gender, withdrawals, daily, funnel, sources, skills };
}
