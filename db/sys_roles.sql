create table sys_roles
(
    id serial primary key,
    name  varchar(50 char) not null  unique,
    description varchar(255 char),
    created_at  timestamp with time zone default now()
);

