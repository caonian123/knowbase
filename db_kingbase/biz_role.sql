create table biz_role
(
    id          serial
        primary key,
    name        varchar(100 char) not null
        constraint ix_biz_role_name
            unique,
    code        varchar(100 char) not null
        constraint ix_biz_role_code
            unique,
    description varchar(255 char)        default ''::varchar,
    is_active   boolean                  default true,
    created_at  timestamp with time zone default CURRENT_TIMESTAMP,
    updated_at  timestamp with time zone
);

comment on table biz_role is '业务角色表';

comment on column biz_role.name is '角色名称';

comment on column biz_role.code is '角色编码';

comment on column biz_role.description is '描述';

comment on column biz_role.is_active is '是否启用';

alter table biz_role
    owner to ybtdata_ts;

INSERT INTO newybt.biz_role ("ID", "NAME", "CODE", "DESCRIPTION", "IS_ACTIVE", "CREATED_AT", "UPDATED_AT") VALUES (1, '企划财务部', 'Financial', '', true, '2026-03-25 15:13:41.000000 +00:00', null);
INSERT INTO newybt.biz_role ("ID", "NAME", "CODE", "DESCRIPTION", "IS_ACTIVE", "CREATED_AT", "UPDATED_AT") VALUES (2, '昆仑健康保险', 'all', '全体员工', true, '2026-03-25 17:20:53.000000 +00:00', null);
