const user = JSON.parse(localStorage.getItem('rs_user'));
if (!user) window.location.replace('signin.html');