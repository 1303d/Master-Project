-- API v1.3.0 (2026-12-07): a read-only employee persona (decision on the 3-browser check: HM, HR, employee).
-- The employee may only list and read requisitions with a posted status; every other write-side endpoint refuses it
-- (app/write.py). 0001 wrote the allowed roles as a CHECK on user_roles.role, so the check is replaced: Postgres drops
-- and re-adds it; SQLite cannot change a CHECK, so the table is rebuilt (foreign keys off, checked before commit).
-- requires: foreign_keys_off

-- postgres-only begin
alter table user_roles drop constraint user_roles_role_check;
alter table user_roles add constraint user_roles_role_check
    check (role in ('hiring_manager', 'hr', 'ta', 'admin', 'employee'));
-- postgres-only end

-- sqlite-only begin
create table user_roles_v13 (
    user_id  text not null references users,
    role     text not null check (role in ('hiring_manager', 'hr', 'ta', 'admin', 'employee')),
    primary key (user_id, role)
);
insert into user_roles_v13 select user_id, role from user_roles;
drop table user_roles;
alter table user_roles_v13 rename to user_roles;
-- sqlite-only end
