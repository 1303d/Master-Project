// SAMPLE DATA · company posts for the employee feed. The company, people and posts are made up
// for the demo. New openings and recognition in the feed come from the live data (store.js,
// evidence-data.js); these are the announcements around them.
// daysAgo places a post in the feed; pinned posts stay on top.

const FEED_POSTS = [
  { by: 'Ana D.', role: 'HR Partner', daysAgo: 1, pinned: true, tag: 'Internal moves',
    title: 'Internal moves are open for Q1',
    text: 'Before we hire outside, we look inside. Openings are listed under Openings in the sidebar, and you can apply in one click. Want hiring managers to find you? Turn on "Open to internal moves" in My profile.' },
  { by: 'Leo Fischer', role: 'Lead · Platform', daysAgo: 3, tag: 'Team news',
    title: 'New deploy pipeline is live',
    text: 'Every service now deploys through the same pipeline, with automatic rollback. Thanks to everyone who tested it over the last month.' },
  { by: 'Rahul Mehta', role: 'Lead · Analytics Engineering', daysAgo: 6, tag: 'Team news',
    title: 'One set of metric definitions',
    text: 'Revenue, active users and churn now mean the same thing in every dashboard. The definitions live in the data catalogue; ask in #analytics if something looks off.' },
  { by: 'Ana D.', role: 'HR Partner', daysAgo: 9, tag: 'Learning',
    title: 'Mentoring sign-ups close Friday',
    text: 'Pair with someone from another team for 3 months. A good way to learn what a role is like before you apply for it.' }
];
