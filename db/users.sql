create table users
(
    id            varchar(64 char)  not null primary key,
    username      varchar(50 char)  not null unique,
    password      varchar(255 char) not null,
    email         varchar(100 char) not null unique,
    avatar        text,
    role          varchar(20 char) default 'user'::varchar
    constraint users_role_check check ((role)::text = ANY ((ARRAY ['user'::varchar, 'admin'::varchar, 'editor'::varchar])::text[])),
    permissions   text[],
    created_at    timestamp        default CURRENT_TIMESTAMP,
    last_login_at timestamp,
    is_active     boolean          default true,
    is_deleted    boolean          default false,
    updated_at    timestamp        default CURRENT_TIMESTAMP,
    org_id        varchar(50 char)
);

comment on table users is '用户信息表';
comment on column users.id is '用户ID';
comment on column users.username is '用户名';
comment on column users.password is '密码（加密存储）';
comment on column users.email is '邮箱地址';
comment on column users.avatar is '头像URL';
comment on column users.role is '角色：user/admin/editor';
comment on column users.permissions is '权限列表';
comment on column users.created_at is '创建时间';
comment on column users.last_login_at is '最后登录时间';
comment on column users.is_active is '是否激活';
comment on column users.is_deleted is '是否删除';
comment on column users.updated_at is '更新时间';
