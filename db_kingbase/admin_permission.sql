create table admin_permission
(
    id          serial
        primary key,
    name        varchar(100 char) not null,
    code        varchar(100 char) not null
        constraint ix_admin_permission_code
            unique,
    description varchar(255 char)        default ''::varchar,
    created_at  timestamp with time zone default CURRENT_TIMESTAMP
);

comment on table admin_permission is '后台权限表（RBAC 权限编码）';

comment on column admin_permission.name is '权限名称';

comment on column admin_permission.code is '权限编码，如 user:read';

comment on column admin_permission.description is '描述';

alter table admin_permission
    owner to ybtdata_ts;

INSERT INTO newybt.admin_permission ("ID", "NAME", "CODE", "DESCRIPTION", "CREATED_AT") VALUES (1, '最高权限', 'super', '', '2026-03-31 14:04:59.000000 +00:00');
INSERT INTO newybt.admin_permission ("ID", "NAME", "CODE", "DESCRIPTION", "CREATED_AT") VALUES (2, '总公司权限', 'headOffice', '', '2026-03-31 14:16:54.000000 +00:00');
