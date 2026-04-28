create table admin_user
(
    id              serial
        primary key,
    username        varchar(100 char) not null
        constraint ix_admin_user_username
            unique,
    hashed_password varchar(255 char) not null,
    email           varchar(255 char)        default ''::varchar,
    is_active       boolean                  default true,
    is_superuser    boolean                  default false,
    avatar          varchar(500 char)        default ''::varchar,
    created_at      timestamp with time zone default CURRENT_TIMESTAMP,
    updated_at      timestamp with time zone
);

comment on table admin_user is '管理员用户表（SQLAdmin 使用）';

comment on column admin_user.username is '用户名';

comment on column admin_user.hashed_password is '密码哈希';

comment on column admin_user.email is '邮箱';

comment on column admin_user.is_active is '是否激活';

comment on column admin_user.is_superuser is '是否超级管理员';

comment on column admin_user.avatar is '头像URL';

alter table admin_user
    owner to ybtdata_ts;

INSERT INTO newybt.admin_user ("ID", "USERNAME", "HASHED_PASSWORD", "EMAIL", "IS_ACTIVE", "IS_SUPERUSER", "AVATAR", "CREATED_AT", "UPDATED_AT") VALUES (1, 'admin1', '$2b$12$GV1qrZopC974o2Kb28c2ie2O0aS68rb5ysf/bwtH6nbwrRUSSBNOe', 'admin@example.com', true, true, null, '2026-03-25 09:58:56.000000 +00:00', '2026-03-30 11:55:06.000000 +00:00');
INSERT INTO newybt.admin_user ("ID", "USERNAME", "HASHED_PASSWORD", "EMAIL", "IS_ACTIVE", "IS_SUPERUSER", "AVATAR", "CREATED_AT", "UPDATED_AT") VALUES (2, 'yatming', '$2b$12$yJXtEZLnLIDxhA7TU4aMGeA//PT13zrb.ogMFfng3AhSWiyxSahX.', 'lihuadong@kunlunhealth.com', true, false, null, '2026-03-25 11:25:41.000000 +00:00', '2026-03-30 10:24:37.000000 +00:00');
INSERT INTO newybt.admin_user ("ID", "USERNAME", "HASHED_PASSWORD", "EMAIL", "IS_ACTIVE", "IS_SUPERUSER", "AVATAR", "CREATED_AT", "UPDATED_AT") VALUES (3, 'admin', '$2b$12$ZWVWWxINPaXYDjlpvRetk.tTK8BltmmbgV9HBMcijW3ZcXo/UnYCi', 'admin@example.com', true, true, '', '2026-03-30 10:09:34.000000 +00:00', null);
INSERT INTO newybt.admin_user ("ID", "USERNAME", "HASHED_PASSWORD", "EMAIL", "IS_ACTIVE", "IS_SUPERUSER", "AVATAR", "CREATED_AT", "UPDATED_AT") VALUES (5, 'admin2', '$2b$12$3b1iVMzNsUENLXc4/.wRCO7JOlwTUMvB9S5G5h5va3W/Zw5l818iC', 'admin@example1234.com', true, true, null, '2026-03-30 11:56:21.000000 +00:00', '2026-03-30 14:00:28.000000 +00:00');
