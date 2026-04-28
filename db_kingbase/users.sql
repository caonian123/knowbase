create table users
(
    id            varchar(64 char)  not null
        primary key,
    username      varchar(50 char)  not null
        unique,
    password      varchar(255 char) not null,
    email         varchar(100 char) not null
        unique,
    avatar        text,
    role          varchar(20 char) default 'user'::varchar
        constraint users_role_check
            check ((role)::text = ANY ((ARRAY ['user'::varchar, 'admin'::varchar, 'editor'::varchar])::text[])),
    permissions   text[],
    created_at    timestamp        default CURRENT_TIMESTAMP,
    last_login_at timestamp,
    is_active     boolean          default true,
    is_deleted    boolean          default false,
    updated_at    timestamp        default CURRENT_TIMESTAMP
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

alter table users
    owner to ybtdata_ts;

INSERT INTO newybt.users ("ID", "USERNAME", "PASSWORD", "EMAIL", "AVATAR", "ROLE", "PERMISSIONS", "CREATED_AT", "LAST_LOGIN_AT", "IS_ACTIVE", "IS_DELETED", "UPDATED_AT") VALUES ('user-002', 'admin', 'admin123', 'admin@example.com', null, 'admin', '{chat,file_upload,user_manage,kb_manage}', '2026-04-23 03:54:41.326693', '2026-04-23 15:21:49.177790', true, false, '2026-04-23 15:21:49.177790');
INSERT INTO newybt.users ("ID", "USERNAME", "PASSWORD", "EMAIL", "AVATAR", "ROLE", "PERMISSIONS", "CREATED_AT", "LAST_LOGIN_AT", "IS_ACTIVE", "IS_DELETED", "UPDATED_AT") VALUES ('user-001', 'demo', '123456', 'demo@example.com', null, 'user', '{chat,file_upload}', '2026-04-23 03:54:41.270396', '2026-04-24 11:05:01.081943', true, false, '2026-04-24 11:05:01.081943');
INSERT INTO newybt.users ("ID", "USERNAME", "PASSWORD", "EMAIL", "AVATAR", "ROLE", "PERMISSIONS", "CREATED_AT", "LAST_LOGIN_AT", "IS_ACTIVE", "IS_DELETED", "UPDATED_AT") VALUES ('test003', 'testuser3', 'test', 'test3@example.com', null, 'user', null, '2026-04-27 17:13:35.223499', null, true, false, '2026-04-27 17:13:35.223499');
INSERT INTO newybt.users ("ID", "USERNAME", "PASSWORD", "EMAIL", "AVATAR", "ROLE", "PERMISSIONS", "CREATED_AT", "LAST_LOGIN_AT", "IS_ACTIVE", "IS_DELETED", "UPDATED_AT") VALUES ('apitest-92700d79', 'apitest_92700d79', '$2b$12$Gg4fGRXEYRGpx1Up3jJmJuWDGM5lRmPmCNncn7oR5ZMcB66c5TBTW', 'apitest_92700d79@example.com', null, 'user', null, '2026-04-27 19:56:40.264046', null, true, false, '2026-04-27 19:56:40.264046');
