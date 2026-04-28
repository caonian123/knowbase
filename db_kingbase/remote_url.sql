create table remote_url
(
    id          serial
        primary key,
    route_key   varchar(100 char) not null
        constraint ix_remote_url_route_key
            unique,
    target_url  varchar(500 char) not null,
    description varchar(255 char)        default ''::varchar,
    headers     text,
    timeout     integer                  default 30,
    is_active   boolean                  default true,
    created_at  timestamp with time zone default CURRENT_TIMESTAMP,
    updated_at  timestamp with time zone
);

comment on table remote_url is '远程地址配置表';

comment on column remote_url.route_key is '路由标识，如 openai、weather';

comment on column remote_url.target_url is '第三方目标地址，如 https://api.openai.com';

comment on column remote_url.description is '描述';

comment on column remote_url.headers is '附加请求头，JSON 格式';

comment on column remote_url.timeout is '超时时间(秒)';

comment on column remote_url.is_active is '是否启用';

alter table remote_url
    owner to ybtdata_ts;

create index ix_remote_url_id
    on remote_url (id);

INSERT INTO newybt.remote_url ("ID", "ROUTE_KEY", "TARGET_URL", "DESCRIPTION", "HEADERS", "TIMEOUT", "IS_ACTIVE", "CREATED_AT", "UPDATED_AT") VALUES (1, 'workflowInvoke', 'http://10.32.8.192:3001/api/v2/workflow/invoke', '工作流请求执行接口', '{"Content-Type": "application/json"}', 60, true, '2026-03-24 17:36:51.000000 +00:00', '2026-03-25 10:57:19.000000 +00:00');
INSERT INTO newybt.remote_url ("ID", "ROUTE_KEY", "TARGET_URL", "DESCRIPTION", "HEADERS", "TIMEOUT", "IS_ACTIVE", "CREATED_AT", "UPDATED_AT") VALUES (3, 'workflowStop', 'http://10.32.8.192:3001/api/v2/workflow/stop', '工作流请求停止接口', '{"Content-Type": "application/json"}', 60, true, '2026-03-25 10:00:00.000000 +00:00', '2026-03-26 13:21:13.000000 +00:00');
