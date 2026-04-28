create table message_feedbacks
(
    id            varchar(64 char) not null
        primary key,
    message_id    varchar(64 char) not null
        references messages
            on delete cascade,
    user_id       varchar(64 char) not null
        references users
            on delete cascade,
    is_like       boolean,
    feedback_text text,
    created_at    timestamp default CURRENT_TIMESTAMP,
    updated_at    timestamp default CURRENT_TIMESTAMP,
    is_deleted    boolean   default false
);

comment on table message_feedbacks is '消息反馈表';

comment on column message_feedbacks.id is '反馈ID';

comment on column message_feedbacks.message_id is '消息ID';

comment on column message_feedbacks.user_id is '用户ID';

comment on column message_feedbacks.is_like is '是否点赞';

comment on column message_feedbacks.feedback_text is '反馈文本';

comment on column message_feedbacks.created_at is '创建时间';

alter table message_feedbacks
    owner to ybtdata_ts;

create index idx_mf_message_id
    on message_feedbacks (message_id);

INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-4f49a7df', 'msg-717b7b7d', 'user-001', false, null, '2026-04-23 16:12:31.132291', '2026-04-23 16:12:31.132291', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-1842c821', 'msg-0b1803d4', 'user-001', true, null, '2026-04-23 14:04:12.310587', '2026-04-23 14:04:12.310587', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-894fc1d1', 'msg-024e879e', 'user-001', false, null, '2026-04-23 14:04:31.170532', '2026-04-23 14:04:31.170532', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-f820bfe1', 'msg-6b9902e3', 'user-002', true, null, '2026-04-23 14:51:26.687092', '2026-04-23 14:51:26.687092', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-55f00b70', 'msg-4ba04158', 'user-002', false, null, '2026-04-23 14:51:22.560965', '2026-04-23 14:51:22.560965', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-6c4a4418', 'msg-e04a097f', 'user-002', true, null, '2026-04-23 14:46:42.681672', '2026-04-23 14:46:42.681672', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-75865e01', 'msg-b08c97ed', 'user-002', false, null, '2026-04-23 15:06:11.762448', '2026-04-23 15:06:11.762448', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-f5ec9553', 'msg-91bcf721', 'user-002', false, null, '2026-04-23 15:19:13.980243', '2026-04-23 15:19:13.980243', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-50fb8afb', 'msg-f5cb4b37', 'user-002', true, null, '2026-04-23 15:19:16.490338', '2026-04-23 15:19:16.490338', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-dc6401a7', 'msg-4c34356c', 'user-001', false, null, '2026-04-23 16:12:33.185373', '2026-04-23 16:12:33.185373', false);
INSERT INTO newybt.message_feedbacks ("ID", "MESSAGE_ID", "USER_ID", "IS_LIKE", "FEEDBACK_TEXT", "CREATED_AT", "UPDATED_AT", "IS_DELETED") VALUES ('fb-41e4ec6b', 'msg-baa8ebd7', 'user-001', false, null, '2026-04-23 16:14:55.798129', '2026-04-23 16:14:55.798129', false);
