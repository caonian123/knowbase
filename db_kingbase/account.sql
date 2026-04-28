create table account
(
    id              serial
        primary key,
    email           varchar(255 char) not null
        constraint ix_account_email
            unique,
    username        varchar(100 char) not null
        constraint ix_account_username
            unique,
    hashed_password varchar(255 char) not null,
    is_active       boolean                  default true,
    is_superuser    boolean                  default false,
    created_at      timestamp with time zone default CURRENT_TIMESTAMP,
    updated_at      timestamp with time zone
);

comment on table account is '业务用户表';

comment on column account.email is '邮箱';

comment on column account.username is '用户名';

comment on column account.hashed_password is '密码哈希（bcrypt）';

comment on column account.is_active is '是否激活';

comment on column account.is_superuser is '是否超级用户';

alter table account
    owner to ybtdata_ts;

create index ix_account_id
    on account (id);

INSERT INTO newybt.account ("ID", "EMAIL", "USERNAME", "HASHED_PASSWORD", "IS_ACTIVE", "IS_SUPERUSER", "CREATED_AT", "UPDATED_AT") VALUES (1, 'lihuadong@kunlunhealth.com', 'lihuadong', '$2b$12$mFbqdHPkhT4i2b/SgKh1qu2tem1ZNNZaV7Hz.EB8kGtJeCo2HkXhS', true, false, '2026-03-24 10:11:34.000000 +00:00', null);
INSERT INTO newybt.account ("ID", "EMAIL", "USERNAME", "HASHED_PASSWORD", "IS_ACTIVE", "IS_SUPERUSER", "CREATED_AT", "UPDATED_AT") VALUES (2, 'lijinru1@kunlunhealth.com', 'lijinru', 'a123456', true, false, '2026-03-26 10:26:10.000000 +00:00', null);
INSERT INTO newybt.account ("ID", "EMAIL", "USERNAME", "HASHED_PASSWORD", "IS_ACTIVE", "IS_SUPERUSER", "CREATED_AT", "UPDATED_AT") VALUES (3, 'diag2@example.com', 'diag2', '$2b$12$a0CIuxkR0XcI2pxWiC45tuTlt.6BTHCIUtetUMujr7MGcJnjtEEmi', true, false, '2026-04-27 06:25:59.959622 +00:00', null);
INSERT INTO newybt.account ("ID", "EMAIL", "USERNAME", "HASHED_PASSWORD", "IS_ACTIVE", "IS_SUPERUSER", "CREATED_AT", "UPDATED_AT") VALUES (4, 'test_c44fa1a1@example.com', 'test_c44fa1a1', '$2b$12$q41bYegaqsGxHFQZ8ezseeBpJf3LcEomT2Oo8JKC6.7Sgt1sG0vQm', true, false, '2026-04-27 06:26:51.770174 +00:00', null);
INSERT INTO newybt.account ("ID", "EMAIL", "USERNAME", "HASHED_PASSWORD", "IS_ACTIVE", "IS_SUPERUSER", "CREATED_AT", "UPDATED_AT") VALUES (5, 'test_e61b45bc@example.com', 'test_e61b45bc', '$2b$12$Cc3TD05ietoBhTHL5D51KO4k7NiXb2j4yr6ySaeIysGLNSvbgYsZa', true, false, '2026-04-27 06:36:18.241910 +00:00', null);
