create table department
(
    id         serial
        primary key,
    name       varchar(100 char) not null,
    parent_id  integer
        constraint fk_dept_parent
            references department,
    company_id integer                  default 0,
    sort       integer                  default 0,
    leader     varchar(100 char)        default ''::varchar,
    status     boolean                  default true,
    created_at timestamp with time zone default CURRENT_TIMESTAMP,
    updated_at timestamp with time zone
);

comment on table department is '部门表';

comment on column department.name is '部门名称';

comment on column department.parent_id is '上级部门ID';

comment on column department.company_id is '所属公司ID';

comment on column department.sort is '排序号';

comment on column department.leader is '部门负责人';

comment on column department.status is '状态：启用/停用';

alter table department
    owner to ybtdata_ts;

