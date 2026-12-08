-- Auth with access approval (branch auth-approval, AUTH_MODE=supabase). One row per Supabase Auth user, made
-- 'pending' on the user's first signed-in request; an admin approves it with a role. Passwords and e-mail addresses
-- stay in Supabase Auth only: this table holds the Auth user id and access fields, no names, no personal fields.
-- An approved user acts in the app as the internal user 'auth:<auth_user_id>' (users / user_roles rows made by the
-- API on approval; their display name is the role label, not a person's name).
create table user_access (
    auth_user_id  text primary key check (length(auth_user_id) between 1 and 64),
    status        text not null check (status in ('pending', 'approved', 'revoked')),
    role          text check (role is null or role in ('hiring_manager', 'hr', 'employee', 'admin')),
    person_id     text check (person_id is null or length(person_id) <= 20),
    approved_by   text check (approved_by is null or length(approved_by) <= 64),
    approved_at   {TS},
    created_at    {TS} not null,
    check (status <> 'pending' or role is null),
    check (status <> 'approved' or role is not null),
    check (role is null or role = 'employee' or person_id is null)
);
create index user_access_status on user_access (status, created_at);
