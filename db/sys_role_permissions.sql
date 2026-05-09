create table sys_role_permissions
(
    id            serial  primary key,
    role_id       integer,
    permission_id integer,
    created_at    timestamp with time zone default now(),
    unique (role_id, permission_id)
);

