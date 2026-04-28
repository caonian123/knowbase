create table sys_user
(
    id          numeric(20)      not null
        primary key,
    username    varchar(50 char) not null,
    password    varchar(100 char),
    real_name   varchar(50 char),
    head_url    varchar(200 char),
    gender      numeric(2),
    email       varchar(100 char),
    mobile      varchar(100 char),
    dept_id     numeric(20),
    super_admin numeric(2),
    status      numeric(2),
    creator     numeric(20),
    create_date date,
    updater     numeric(20),
    update_date date
);

alter table sys_user
    owner to ybtdata_ts;

