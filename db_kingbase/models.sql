create table models
(
    id          varchar(64 char)  not null
        primary key,
    name        varchar(100 char) not null,
    description text,
    icon        text,
    max_tokens  integer,
    is_active   boolean   default true,
    sort_order  integer   default 0,
    created_at  timestamp default CURRENT_TIMESTAMP,
    updated_at  timestamp default CURRENT_TIMESTAMP
);

comment on table models is '模型表';

comment on column models.id is '模型ID';

comment on column models.name is '模型名称';

comment on column models.description is '描述';

comment on column models.icon is '图标URL';

comment on column models.max_tokens is '最大Token数';

comment on column models.is_active is '是否激活';

comment on column models.sort_order is '排序';

comment on column models.created_at is '创建时间';

comment on column models.updated_at is '更新时间';

alter table models
    owner to ybtdata_ts;

INSERT INTO newybt.models ("ID", "NAME", "DESCRIPTION", "ICON", "MAX_TOKENS", "IS_ACTIVE", "SORT_ORDER", "CREATED_AT", "UPDATED_AT") VALUES ('gpt-4', 'GPT-4', '强大的大模型，适合复杂任务', null, 8192, true, 1, '2026-04-23 03:54:41.377351', '2026-04-23 03:54:41.377351');
INSERT INTO newybt.models ("ID", "NAME", "DESCRIPTION", "ICON", "MAX_TOKENS", "IS_ACTIVE", "SORT_ORDER", "CREATED_AT", "UPDATED_AT") VALUES ('gpt-3.5-turbo', 'GPT-3.5 Turbo', '快速且经济，适合日常对话', null, 4096, true, 2, '2026-04-23 03:54:41.377351', '2026-04-23 03:54:41.377351');
INSERT INTO newybt.models ("ID", "NAME", "DESCRIPTION", "ICON", "MAX_TOKENS", "IS_ACTIVE", "SORT_ORDER", "CREATED_AT", "UPDATED_AT") VALUES ('claude-3-opus', 'Claude-3 Opus', '擅长分析和创作', null, 204800, true, 3, '2026-04-23 03:54:41.377351', '2026-04-23 03:54:41.377351');
INSERT INTO newybt.models ("ID", "NAME", "DESCRIPTION", "ICON", "MAX_TOKENS", "IS_ACTIVE", "SORT_ORDER", "CREATED_AT", "UPDATED_AT") VALUES ('deepseek-v2', 'DeepSeek V2', '国产大模型，中文能力强', null, 32768, true, 4, '2026-04-23 03:54:41.377351', '2026-04-23 03:54:41.377351');
INSERT INTO newybt.models ("ID", "NAME", "DESCRIPTION", "ICON", "MAX_TOKENS", "IS_ACTIVE", "SORT_ORDER", "CREATED_AT", "UPDATED_AT") VALUES ('minimax-27', 'MiniMax-27', '国产模型，高性能', null, 65536, true, 5, '2026-04-23 03:54:41.377351', '2026-04-23 03:54:41.377351');
