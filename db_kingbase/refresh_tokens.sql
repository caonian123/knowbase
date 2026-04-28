create table refresh_tokens
(
    id         varchar(64 char)  not null
        primary key,
    user_id    varchar(64 char)  not null
        references users
            on delete cascade,
    token      varchar(255 char) not null,
    created_at timestamp default CURRENT_TIMESTAMP,
    expires_at timestamp         not null,
    is_revoked boolean   default false
);

comment on table refresh_tokens is '刷新令牌表';

comment on column refresh_tokens.id is 'ID';

comment on column refresh_tokens.user_id is '用户ID';

comment on column refresh_tokens.token is '刷新令牌';

comment on column refresh_tokens.created_at is '创建时间';

comment on column refresh_tokens.expires_at is '过期时间';

comment on column refresh_tokens.is_revoked is '是否吊销';

alter table refresh_tokens
    owner to ybtdata_ts;

create index idx_rt_user_id
    on refresh_tokens (user_id);

create index idx_rt_token
    on refresh_tokens (token);

