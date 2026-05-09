create table sys_user_roles
(
    id         serial  primary key,
    user_id    varchar(64 char),
    role_id    integer,
    created_at timestamp with time zone default now()
);


