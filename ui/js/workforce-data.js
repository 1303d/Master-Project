// SAMPLE DATA · synthetic workforce numbers for the HR dashboard. Every department, lead and
// number here is made up for the demo. Replace with the HRIS feed when it is connected.
//
// DEPARTMENTS: headcount, the lead HR contacts, and people who left per month for the last
// 12 months (oldest first), split by reason. OPEN_ROLES: roles open in other departments;
// the dashboard adds Rolesmith's own roles (store.js) on top.

const LONG_OPEN_DAYS = 45;   // a role open longer than this raises an alert

// Month labels for the last 12 months, oldest first, ending with the current month.
const WF_MONTHS = (() => {
  const out = [];
  const d = new Date();
  d.setDate(1);
  for (let i = 11; i >= 0; i--) {
    const m = new Date(d.getFullYear(), d.getMonth() - i, 1);
    out.push(m.toLocaleDateString('en-GB', { month: 'short' }));
  }
  return out;
})();

// [resigned, laid off] per month, oldest first. Hand-written so the story is stable:
// Customer Support has a layoff round 2 months ago; Data Platform loses people steadily.
const DEPARTMENTS = [
  { dept: 'Data Platform', headcount: 42,
    lead: { name: 'Maya Chen', email: 'maya@northbeam.io', title: 'Hiring Manager · Data Platform' },
    months: [[0,0],[1,0],[0,0],[1,0],[0,0],[0,0],[1,0],[0,0],[1,0],[1,0],[2,0],[1,0]] },
  { dept: 'Analytics Engineering', headcount: 28,
    lead: { name: 'Rahul Mehta', email: 'rahul.mehta@northbeam.io', title: 'Lead · Analytics Engineering' },
    months: [[1,0],[0,0],[0,0],[0,0],[1,0],[0,0],[0,0],[1,0],[0,0],[1,0],[0,1],[1,0]] },
  { dept: 'Business Intelligence', headcount: 19,
    lead: { name: 'Chloe Martin', email: 'chloe.martin@northbeam.io', title: 'Lead · Business Intelligence' },
    months: [[0,0],[0,0],[1,0],[0,0],[0,0],[0,0],[0,0],[0,0],[1,0],[1,0],[1,0],[1,0]] },
  { dept: 'Cloud Ops', headcount: 35,
    lead: { name: 'Daniel Kim', email: 'daniel.kim@northbeam.io', title: 'Lead · Cloud Ops' },
    months: [[0,0],[1,0],[0,0],[0,0],[0,0],[1,0],[0,0],[0,0],[0,0],[0,3],[1,0],[0,0]] },
  { dept: 'ML Engineering', headcount: 24,
    lead: { name: 'Aisha Bello', email: 'aisha.bello@northbeam.io', title: 'Lead · ML Engineering' },
    months: [[0,0],[0,0],[0,0],[1,0],[0,0],[0,0],[0,0],[1,0],[0,0],[1,0],[0,0],[1,0]] },
  { dept: 'Customer Support', headcount: 60,
    lead: { name: 'Tom Becker', email: 'tom.becker@northbeam.io', title: 'Lead · Customer Support' },
    months: [[1,0],[1,0],[0,0],[1,0],[1,0],[0,0],[1,0],[1,0],[1,0],[2,4],[1,0],[2,0]] },
  { dept: 'Finance Systems', headcount: 16,
    lead: { name: 'Nina Patel', email: 'nina.patel@northbeam.io', title: 'Lead · Finance Systems' },
    months: [[0,0],[0,0],[0,0],[0,0],[1,0],[0,0],[0,0],[0,0],[0,0],[0,0],[1,0],[0,0]] },
  { dept: 'Platform', headcount: 30,
    lead: { name: 'Leo Fischer', email: 'leo.fischer@northbeam.io', title: 'Lead · Platform' },
    months: [[0,0],[0,0],[1,0],[0,0],[0,0],[0,0],[0,0],[0,0],[0,0],[0,2],[0,0],[0,0]] }
];

const OPEN_ROLES = [
  { title: 'Senior Data Engineer',      dept: 'Data Platform',         days: 52 },
  { title: 'Analytics Engineer',        dept: 'Analytics Engineering', days: 18 },
  { title: 'BI Developer',              dept: 'Business Intelligence', days: 61 },
  { title: 'Site Reliability Engineer', dept: 'Cloud Ops',             days: 12 },
  { title: 'Support Specialist',        dept: 'Customer Support',      days: 9 },
  { title: 'ML Engineer',               dept: 'ML Engineering',        days: 47 }
];

// Rolesmith's own hiring managers belong to a department (for adding their roles above).
const OWNER_DEPT = { 'Maya Chen': 'Data Platform' };

function leadFor(dept) {
  return (DEPARTMENTS.find((d) => d.dept === dept) || {}).lead;
}
