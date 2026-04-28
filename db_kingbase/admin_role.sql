create table admin_role
(
    id          serial
        primary key,
    name        varchar(100 char) not null
        constraint ix_admin_role_name
            unique,
    code        varchar(100 char) not null
        constraint ix_admin_role_code
            unique,
    description varchar(255 char)        default ''::varchar,
    is_active   boolean                  default true,
    created_at  timestamp with time zone default CURRENT_TIMESTAMP
);

comment on table admin_role is '后台角色表';

comment on column admin_role.name is '角色名称';

comment on column admin_role.code is '角色编码';

comment on column admin_role.description is '描述';

comment on column admin_role.is_active is '是否启用';

alter table admin_role
    owner to ybtdata_ts;

INSERT INTO newybt.admin_role ("ID", "NAME", "CODE", "DESCRIPTION", "IS_ACTIVE", "CREATED_AT") VALUES (1, '系统管理员', 'admin', null, true, '2026-03-25 12:00:00.000000 +00:00');
INSERT INTO newybt.admin_role ("ID", "NAME", "CODE", "DESCRIPTION", "IS_ACTIVE", "CREATED_AT") VALUES (2, '总公司管理员', 'headAdmin', null, true, '2026-03-31 14:17:55.000000 +00:00');
