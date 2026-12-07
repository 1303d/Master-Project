const user = JSON.parse(localStorage.getItem('rs_user'));
if (!user) window.location.replace('signin.html');

// Each kind of user has one home. A page meant for someone else sends you to yours.
const HOME = { HM: 'hm.html', HR: 'hr.html', EMP: 'employee.html' };
function requireRole(role) {
  if (user && user.role !== role) window.location.replace(HOME[user.role] || 'signin.html');
}
