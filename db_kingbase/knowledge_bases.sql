create table knowledge_bases
(
    id             varchar(64 char)  not null
        primary key,
    name           varchar(200 char) not null,
    description    text,
    icon           text,
    document_count integer   default 0,
    created_by     varchar(64 char)
                                     references users
                                         on delete set null,
    created_at     timestamp default CURRENT_TIMESTAMP,
    updated_at     timestamp default CURRENT_TIMESTAMP,
    is_deleted     boolean   default false
);

comment on table knowledge_bases is '知识库表';

comment on column knowledge_bases.id is '知识库ID';

comment on column knowledge_bases.name is '知识库名称';

comment on column knowledge_bases.description is '描述';

comment on column knowledge_bases.icon is '图标URL';

comment on column knowledge_bases.document_count is '文档数量';

comment on column knowledge_bases.created_by is '创建者';

comment on column knowledge_bases.created_at is '创建时间';

comment on column knowledge_bases.updated_at is '更新时间';

comment on column knowledge_bases.is_deleted is '是否删除';

alter table knowledge_bases
    owner to ybtdata_ts;

create index idx_kb_created_by
    on knowledge_bases (created_by);

INSERT INTO newybt.knowledge_bases ("ID", "NAME", "DESCRIPTION", "ICON", "DOCUMENT_COUNT", "CREATED_BY", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('kb-1', '产品文档1', '产品相关文档和手册', null, 128, 'user-001', '2026-04-23 03:54:41.467015', '2026-04-23 05:23:57.962459', false);
INSERT INTO newybt.knowledge_bases ("ID", "NAME", "DESCRIPTION", "ICON", "DOCUMENT_COUNT", "CREATED_BY", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('kb-3', '企业知识库1', '企业内部知识库', null, 512, 'user-002', '2026-04-23 03:54:41.467015', '2026-04-23 05:23:57.962459', false);
INSERT INTO newybt.knowledge_bases ("ID", "NAME", "DESCRIPTION", "ICON", "DOCUMENT_COUNT", "CREATED_BY", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('kb-2', '技术架构1', '系统架构和API文档', null, 256, 'user-001', '2026-04-23 03:54:41.467015', '2026-04-23 05:23:57.962459', false);
INSERT INTO newybt.knowledge_bases ("ID", "NAME", "DESCRIPTION", "ICON", "DOCUMENT_COUNT", "CREATED_BY", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('kb-4', '法规政策1', '相关法规和政策文件', null, 64, 'user-002', '2026-04-23 03:54:41.467015', '2026-04-23 05:23:57.962459', false);
