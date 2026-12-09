// Synthetic recognition data for the demo (Dataset A in EVIDENCE-DATA.md).
// 10 invented employees. Requirement ids match js/data.js (T_S… tasks, SK_S… skills);
// on Sunday they become the real task_id / canonical_skill_id values.
//
// Shapes follow EVIDENCE-DATA.md:
//   PEOPLE[].ev      requirement id -> [level, moments]
//   CAND_MSGS        person id -> requirement id -> the messages behind those moments; `hit` is the evidence span
//   optIn: false     the person is counted, but never named, listed or quoted (no messages here)
//
// Rule: a moment counts only if its written text matched the requirement. An award with no text
// cannot be linked to any skill, so it is not counted. For opted-in people, the moments number
// always equals the number of messages in CAND_MSGS.
//
// Built in gaps on purpose: T_S02 (data models) and SK_S10 (ETL) are core but have no recognition.

const EVIDENCE_MONTHS = 12;
const MIN_CORE_FOR_CANDIDATE = 3;

const PEOPLE = [
  { id: 'p1',  name: 'Amara Okafor',      email: 'amara.okafor@northbeam.io', team: 'Data Platform',    optIn: true,
    ev: { T_S01: ['Independently', 2], SK_S09: ['Advanced', 2], SK_S01: ['Advanced', 1], SK_S05: ['Intermediate', 1] } },
  { id: 'p2',  name: 'Marcus Owens',    email: 'marcus.owens@northbeam.io', team: 'Analytics Eng',    optIn: true,
    ev: { SK_S02: ['Advanced', 2], T_S03: ['Independently', 1], SK_S09: ['Intermediate', 1], SK_S13: ['Intermediate', 1] } },
  { id: 'p3',  name: 'Lena Weber',      email: 'lena.weber@northbeam.io', team: 'Cloud Ops',        optIn: true,
    ev: { T_S03: ['Independently', 1], SK_S01: ['Intermediate', 1], SK_S03: ['Intermediate', 1] } },
  { id: 'p4',  name: 'Arjun Shah',      email: 'arjun.shah@northbeam.io', team: 'BI',               optIn: true,
    ev: { SK_S02: ['Basic', 1] } },
  { id: 'p5',  name: 'Sofia Ramos',     email: 'sofia.ramos@northbeam.io', team: 'Data Platform',    optIn: true,
    ev: { T_S01: ['With support', 1], SK_S09: ['Intermediate', 1], SK_S02: ['Intermediate', 1] } },
  { id: 'p6',  name: 'Kenji Tanaka',    email: 'kenji.tanaka@northbeam.io', team: 'ML Engineering',   optIn: true,
    ev: { SK_S01: ['Advanced', 1], SK_S03: ['Advanced', 1] } },
  { id: 'p7',  name: 'Hannah Brooks',   email: 'hannah.brooks@northbeam.io', team: 'Data Platform',    optIn: false,
    ev: { T_S01: ['Independently', 3], SK_S09: ['Advanced', 3] } },
  { id: 'p8',  name: 'Omar Farouk',     email: 'omar.farouk@northbeam.io', team: 'Support',          optIn: true,
    ev: { T_S03: ['With support', 1] } },
  { id: 'p9',  name: 'Grace Liu',       email: 'grace.liu@northbeam.io', team: 'Finance Systems',  optIn: true,
    ev: { SK_S02: ['Advanced', 1], SK_S13: ['Advanced', 1] } },
  { id: 'p10', name: 'Diego Morales',   email: 'diego.morales@northbeam.io', team: 'Platform',         optIn: true,
    ev: { SK_S05: ['Advanced', 1], T_S01: ['Independently', 1], SK_S01: ['Intermediate', 1] } }
];

const CAND_MSGS = {
  p1: {
    T_S01: [
      { award: 'Gold', value: 'Own it', from: 'Finance Systems', when: 'Oct', congrats: 18, level: 'Independently',
        task: 'move billing data into the warehouse',
        pre: 'When finance needed daily revenue numbers, you ',
        hit: 'built the feed that pulls billing data into the warehouse every night',
        post: '. Month-end close went from four days to one.' },
      { award: 'Silver', value: 'Better together', from: 'Product Analytics', when: 'Aug', congrats: 9, level: 'Independently',
        task: 'connect app events to reporting',
        pre: 'Thank you for ',
        hit: 'setting up the flow that lands app events in our reporting tables within the hour',
        post: '. Our dashboards finally match what customers see.' }
    ],
    SK_S09: [
      { award: 'Gold', value: 'Own it', from: 'Data Platform', when: 'Nov', congrats: 22, level: 'Advanced',
        task: 'rebuild a fragile nightly job',
        pre: 'The old nightly job broke every other week. You ',
        hit: 'redesigned the whole flow so a failed step retries on its own and nothing downstream runs on half-loaded data',
        post: ', and we have not been paged since.' },
      { award: 'Silver', value: 'Better together', from: 'Marketing Ops', when: 'Sep', congrats: 7, level: 'Advanced',
        task: 'trace missing campaign data',
        pre: 'You ',
        hit: 'mapped every hop our campaign data takes from the ad platforms to the warehouse',
        post: ' and fixed the two places it was quietly dropping rows.' }
    ],
    SK_S01: [
      { award: 'Bronze', value: 'Own it', from: 'Data Platform', when: 'Jul', congrats: 5, level: 'Advanced',
        task: 'automate a manual cleanup',
        pre: 'Instead of another week of spreadsheets, you ',
        hit: 'wrote a script that cleans and de-duplicates the vendor files automatically',
        post: '. It saves the team hours every Monday.' }
    ],
    SK_S05: [
      { award: 'Thanks', value: 'Better together', from: 'Data Platform', when: 'Oct', congrats: 3, level: 'Intermediate',
        task: 'schedule data jobs',
        pre: 'Thanks for ',
        hit: 'moving all our scattered cron jobs into one scheduler with alerts',
        post: '. The morning checks are much calmer.' }
    ]
  },
  p2: {
    SK_S02: [
      { award: 'Gold', value: 'Customer first', from: 'Customer Success', when: 'Nov', congrats: 15, level: 'Advanced',
        task: 'answer a customer data question fast',
        pre: 'A key customer asked why their usage numbers looked off. You ',
        hit: 'wrote the queries that traced it to a timezone join in under an hour',
        post: ' and we answered them the same day.' },
      { award: 'Silver', value: 'Own it', from: 'Finance Systems', when: 'Sep', congrats: 8, level: 'Advanced',
        task: 'speed up a slow report',
        pre: 'The quarterly report used to take 40 minutes to load. You ',
        hit: 'rewrote the queries behind it so it opens in seconds',
        post: '.' }
    ],
    T_S03: [
      { award: 'Silver', value: 'Own it', from: 'Data Platform', when: 'Oct', congrats: 11, level: 'Independently',
        task: 'catch bad data before a release',
        pre: 'You noticed the conversion numbers jumped overnight, ',
        hit: 'tracked it to a broken upstream feed and held the release until it was fixed',
        post: '. That saved us a very awkward board slide.' }
    ],
    SK_S09: [
      { award: 'Thanks', value: 'Better together', from: 'Analytics', when: 'Aug', congrats: 4, level: 'Intermediate',
        task: 'untangle duplicated order data',
        pre: 'Thanks for ',
        hit: 'pairing with us to find where the orders data was being copied twice',
        post: '.' }
    ],
    SK_S13: [
      { award: 'Bronze', value: 'Customer first', from: 'Support', when: 'Jul', congrats: 3, level: 'Intermediate',
        task: 'stop empty exports',
        pre: 'You ',
        hit: 'added row-count checks so support stops sending customers empty exports',
        post: '.' }
    ]
  },
  p3: {
    SK_S01: [
      { award: 'Silver', value: 'Own it', from: 'Cloud Ops', when: 'Aug', congrats: 6, level: 'Intermediate',
        task: 'find unused storage',
        pre: 'You ',
        hit: 'wrote a small script that checks every storage bucket and flags the ones nobody has touched in a year',
        post: '. We cut the bill by a fifth.' }
    ],
    T_S03: [
      { award: 'Gold', value: 'Own it', from: 'Cloud Ops', when: 'Nov', congrats: 19, level: 'Independently',
        task: 'recover failed loads after an outage',
        pre: 'When the storage outage hit at 2 a.m., you ',
        hit: 'reran every failed load in the right order and checked the numbers matched before anyone logged on',
        post: '.' }
    ],
    SK_S03: [
      { award: 'Silver', value: 'Own it', from: 'ML Engineering', when: 'Sep', congrats: 6, level: 'Intermediate',
        task: 'run a two-year backfill',
        pre: 'You ',
        hit: 'split the two-year backfill across the cluster so it finished over a weekend instead of two weeks',
        post: '.' }
    ]
  },
  p4: {
    SK_S02: [
      { award: 'Thanks', value: 'Customer first', from: 'Sales', when: 'Jul', congrats: 2, level: 'Basic',
        task: 'pull a late-renewal list',
        pre: 'Thanks for ',
        hit: 'pulling the list of accounts that renewed late last quarter',
        post: ' so quickly.' }
    ]
  },
  p5: {
    SK_S09: [
      { award: 'Silver', value: 'Better together', from: 'Sales Ops', when: 'Oct', congrats: 10, level: 'Intermediate',
        task: 'bring CRM data into the warehouse',
        pre: 'Thank you for ',
        hit: 'getting the CRM data flowing into the warehouse so sales and finance finally use the same numbers',
        post: '.' }
    ],
    T_S01: [
      { award: 'Bronze', value: 'Own it', from: 'Data Platform', when: 'Nov', congrats: 5, level: 'With support',
        task: 'ship a first production feed',
        pre: 'Great first quarter! With a little help from the team you ',
        hit: 'shipped your first production feed for the support tickets',
        post: ' and documented it really well.' }
    ],
    SK_S02: [
      { award: 'Thanks', value: 'Customer first', from: 'Customer Success', when: 'Aug', congrats: 2, level: 'Intermediate',
        task: 'pull a renewal list',
        pre: 'Thanks for ',
        hit: 'pulling the renewal list with the exact filters we needed',
        post: ' on a Friday afternoon.' }
    ]
  },
  p6: {
    SK_S01: [
      { award: 'Gold', value: 'Own it', from: 'ML Engineering', when: 'Oct', congrats: 16, level: 'Advanced',
        task: 'build shared data-prep tooling',
        pre: 'You ',
        hit: 'built the internal library everyone now uses to prepare training data',
        post: '. Three teams adopted it within a month.' }
    ],
    SK_S03: [
      { award: 'Silver', value: 'Better together', from: 'Data Platform', when: 'Nov', congrats: 8, level: 'Advanced',
        task: 'tune the heaviest batch job',
        pre: 'You ',
        hit: 'tuned the heaviest batch job so it uses half the compute and finishes before 6 a.m.',
        post: '' }
    ]
  },
  p8: {
    T_S03: [
      { award: 'Thanks', value: 'Better together', from: 'Support', when: 'Sep', congrats: 3, level: 'With support',
        task: 'flag a stale dashboard',
        pre: 'Thanks for ',
        hit: 'spotting that the support dashboard had stopped updating and raising it with the data team',
        post: ' before the weekly review.' }
    ]
  },
  p9: {
    SK_S02: [
      { award: 'Silver', value: 'Own it', from: 'Finance Systems', when: 'Nov', congrats: 9, level: 'Advanced',
        task: 'reconcile ledgers for audit',
        pre: 'You ',
        hit: 'wrote the reconciliation queries that matched every ledger line to its invoice',
        post: '. Audit signed off with zero findings.' }
    ],
    SK_S13: [
      { award: 'Gold', value: 'Customer first', from: 'Finance', when: 'Sep', congrats: 14, level: 'Advanced',
        task: 'stop wrong invoices',
        pre: 'You ',
        hit: 'set up the checks that stop an invoice run when the totals do not add up',
        post: '. Not one wrong invoice since.' }
    ]
  },
  p10: {
    SK_S05: [
      { award: 'Silver', value: 'Own it', from: 'Platform', when: 'Oct', congrats: 7, level: 'Advanced',
        task: 'rebuild the job schedule',
        pre: 'You ',
        hit: 'rebuilt the job schedule so dependencies run in order and failures alert the right person',
        post: '.' }
    ],
    T_S01: [
      { award: 'Thanks', value: 'Better together', from: 'Data Platform', when: 'Aug', congrats: 3, level: 'Independently',
        task: 'add a new data source',
        pre: 'Thanks for ',
        hit: 'adding the payments source end to end in two days',
        post: '.' }
    ],
    SK_S01: [
      { award: 'Thanks', value: 'Own it', from: 'Platform', when: 'Jul', congrats: 4, level: 'Intermediate',
        task: 'automate a cost report',
        pre: 'You ',
        hit: 'automated the weekly cost report with a short script',
        post: ' so nobody has to copy numbers by hand.' }
    ]
  }
};

// Work people are clearly recognised for that the taxonomy has no slot for.
const EXTRA_REC = [
  { text: 'Incident postmortems', rec: 8, ppl: 4, why: 'No standard match yet. May be emerging.' },
  { text: 'Mentoring new analysts', rec: 5, ppl: 3, why: 'Recognised often, but rarely asked for in postings.' }
];
