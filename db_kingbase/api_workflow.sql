create table api_workflow
(
    id         serial
        primary key,
    flow_name  varchar(100 char) not null,
    flow_id    varchar(100 char) not null
        constraint ix_api_workflow_flow_id
            unique,
    flow_desc  varchar(500 char)        default ''::varchar,
    bsflow_key varchar(200 char) not null,
    icon       varchar(500 char)        default ''::varchar,
    is_active  boolean                  default true,
    created_at timestamp with time zone default CURRENT_TIMESTAMP,
    updated_at timestamp with time zone
);

comment on table api_workflow is '智能体配置表';

comment on column api_workflow.flow_name is '应用名称';

comment on column api_workflow.flow_id is '应用ID';

comment on column api_workflow.flow_desc is '描述';

comment on column api_workflow.bsflow_key is 'bisheng的工作流';

comment on column api_workflow.icon is '图标URL';

comment on column api_workflow.is_active is '是否启用';

alter table api_workflow
    owner to ybtdata_ts;

INSERT INTO newybt.api_workflow ("ID", "FLOW_NAME", "FLOW_ID", "FLOW_DESC", "BSFLOW_KEY", "ICON", "IS_ACTIVE", "CREATED_AT", "UPDATED_AT") VALUES (1, '智能费控小助手', 'K8F2X9Z7B3N1M0Q4R6T8Y0U2I4O6P8A1S3D5', '财务费控助手', '0ea1a2fd85f944a490febdae11a9c709', 'https://testimg.kunlunhealth.com.cn/zhinengfeikong.png', true, '2026-03-25 15:11:05.000000 +00:00', '2026-03-26 15:03:49.000000 +00:00');
INSERT INTO newybt.api_workflow ("ID", "FLOW_NAME", "FLOW_ID", "FLOW_DESC", "BSFLOW_KEY", "ICON", "IS_ACTIVE", "CREATED_AT", "UPDATED_AT") VALUES (2, '监管制度管理', 'L4V7C1K9E3H8J2F5D0S6P9A7Q0Z2X5B3N1M8', '监管制度管理', '1162c244fe7347a6b5e8a355abc9def2', 'https://testimg.kunlunhealth.com.cn/jianguanzhidu.png', true, '2026-03-25 17:23:46.000000 +00:00', '2026-03-26 15:04:13.000000 +00:00');
