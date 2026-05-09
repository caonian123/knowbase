create table sys_permissions
(
    id  serial primary key,
    name  varchar(100 char) not null  unique,
    description varchar(255 char),
    created_at  timestamp with time zone default now()
);
