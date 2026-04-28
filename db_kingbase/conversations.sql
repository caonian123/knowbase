create table conversations
(
    id         varchar(64 char)  not null
        primary key,
    user_id    varchar(64 char)  not null
        references users
            on delete cascade,
    title      varchar(200 char) not null,
    preview    text,
    created_at timestamp default CURRENT_TIMESTAMP,
    updated_at timestamp default CURRENT_TIMESTAMP,
    is_deleted boolean   default false
);

comment on table conversations is '会话表';

comment on column conversations.id is '会话ID';

comment on column conversations.user_id is '用户ID';

comment on column conversations.title is '会话标题';

comment on column conversations.preview is '预览内容';

comment on column conversations.created_at is '创建时间';

comment on column conversations.updated_at is '更新时间';

comment on column conversations.is_deleted is '是否删除';

alter table conversations
    owner to ybtdata_ts;

create index idx_conv_user_id
    on conversations (user_id);

create index idx_conv_updated_at
    on conversations (updated_at desc);

INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-test1', 'user-001', '如何使用智能问答', '你好，我想了解...', '2026-04-23 01:54:41.762809', '2026-04-23 02:54:41.762809', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-test2', 'user-001', '产品文档咨询', '请问这个功能...', '2026-04-22 03:54:41.762809', '2026-04-22 02:54:41.762809', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-8283df93', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 13:24:09.468530', '2026-04-23 13:24:09.838172', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-758ba355', 'user-001', '帮我设计一个方案', '帮我设计一个方案', '2026-04-23 13:24:49.199402', '2026-04-23 13:24:49.530741', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-392d95e4', 'user-001', '帮我整理数据', '帮我整理数据', '2026-04-23 13:26:32.688690', '2026-04-23 13:26:43.650020', true);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-dc30ed16', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 13:33:59.486274', '2026-04-23 13:33:59.985545', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-e9270f52', 'user-001', '帮我', e'感谢您的提问！关于\'帮我写一段代码\'，我有以下见解：

这是一个很好的问题。让我从多个角度来分析：
', '2026-04-23 13:35:06.533746', '2026-04-23 14:06:02.703182', true);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-d71aac48', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 14:56:52.984372', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-be4cacad', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 14:58:00.687827', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-68cbdb76', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 14:44:19.901570', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-ccf88827', 'user-001', '帮我写一段代码', 'hahahah', '2026-04-23 15:00:31.638949', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-344b5436', 'user-001', '帮我设计一个方案', '哈哈哈哈哈', '2026-04-23 15:01:23.219676', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-6ca64f7f', 'user-001', 'hahahah', 'hahahah', '2026-04-23 15:22:05.436802', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-30507da6', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 14:57:38.010669', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-7a2cc202', 'user-001', '帮我写一段代码', '', '2026-04-23 15:19:34.591798', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-e1371c95', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 15:18:56.647028', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-5a45baa3', 'user-001', 'hahah', 'hahah', '2026-04-23 15:22:19.579938', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-d1bcf4e1', 'user-001', '帮我写一段代码', '帮我写一段代码', '2026-04-23 15:21:53.465086', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-63c05709', 'user-001', '帮我设计一个方案', '帮我设计一个方案', '2026-04-23 14:47:18.744031', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-a3a0cd8a', 'user-001', '1111', '1111', '2026-04-23 14:57:19.164164', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-9c2e9889', 'user-001', '帮我整理数据', '帮我整理数据', '2026-04-23 14:51:05.180353', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-74299d44', 'user-001', '帮我写一段代码', '', '2026-04-23 15:19:30.104250', '2026-04-23 07:32:51.988947', false);
INSERT INTO newybt.conversations ("ID", "USER_ID", "TITLE", "PREVIEW", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('conv-b73b8cc1', 'user-001', '帮我写一段代码', '哈哈哈', '2026-04-23 15:49:20.931582', '2026-04-23 16:13:39.987289', false);
