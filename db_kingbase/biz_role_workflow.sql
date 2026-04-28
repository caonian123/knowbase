create table biz_role_workflow
(
    role_id     integer not null
        constraint fk_brw_role
            references biz_role
            on delete cascade,
    workflow_id integer not null
        constraint fk_brw_wf
            references api_workflow
            on delete cascade,
    primary key (role_id, workflow_id)
);

comment on table biz_role_workflow is '业务角色智能体关联表';

alter table biz_role_workflow
    owner to ybtdata_ts;

INSERT INTO newybt.biz_role_workflow ("ROLE_ID", "WORKFLOW_ID") VALUES (1, 1);
INSERT INTO newybt.biz_role_workflow ("ROLE_ID", "WORKFLOW_ID") VALUES (1, 2);
INSERT INTO newybt.biz_role_workflow ("ROLE_ID", "WORKFLOW_ID") VALUES (2, 2);
