create table sys_organizations
(
    id  serial  primary key,
    name varchar(100 char) not null,
    parent_id  integer references sys_organizations,
    path       varchar(500 char),
    level      integer,
    created_at timestamp with time zone default now()
);


