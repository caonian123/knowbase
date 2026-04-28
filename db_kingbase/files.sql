create table files
(
    id            varchar(64 char)  not null
        primary key,
    user_id       varchar(64 char)
                                    references users
                                        on delete set null,
    message_id    varchar(64 char)
                                    references messages
                                        on delete set null,
    original_name varchar(255 char) not null,
    file_name     varchar(255 char) not null,
    file_path     text              not null,
    file_size     bigint            not null,
    mime_type     varchar(100 char),
    file_type     varchar(50 char),
    created_at    timestamp default CURRENT_TIMESTAMP,
    is_deleted    boolean   default false
);

comment on table files is '文件表';

comment on column files.id is '文件ID';

comment on column files.user_id is '上传用户ID';

comment on column files.message_id is '关联的消息ID';

comment on column files.original_name is '原始文件名';

comment on column files.file_name is '保存的文件名';

comment on column files.file_path is '文件路径';

comment on column files.file_size is '文件大小（字节）';

comment on column files.mime_type is 'MIME类型';

comment on column files.file_type is '文件类型';

comment on column files.created_at is '创建时间';

comment on column files.is_deleted is '是否删除';

alter table files
    owner to ybtdata_ts;

create index idx_file_user_id
    on files (user_id);

create index idx_file_message_id
    on files (message_id);

INSERT INTO newybt.files ("ID", "USER_ID", "MESSAGE_ID", "ORIGINAL_NAME", "FILE_NAME", "FILE_PATH", "FILE_SIZE", "MIME_TYPE", "FILE_TYPE", "CREATED_AT", "IS_DELETED") VALUES ('a27556eae7cd4f0d', null, null, 'test.txt', 'a27556eae7cd4f0d.txt', './uploads/a27556eae7cd4f0d.txt', 24, 'text/plain', 'text', '2026-04-27 20:13:16.155026', true);
INSERT INTO newybt.files ("ID", "USER_ID", "MESSAGE_ID", "ORIGINAL_NAME", "FILE_NAME", "FILE_PATH", "FILE_SIZE", "MIME_TYPE", "FILE_TYPE", "CREATED_AT", "IS_DELETED") VALUES ('e3e5c8815dc749fa', null, null, 'test.txt', 'e3e5c8815dc749fa.txt', './uploads/e3e5c8815dc749fa.txt', 24, 'text/plain', 'text', '2026-04-27 20:17:41.602783', true);
