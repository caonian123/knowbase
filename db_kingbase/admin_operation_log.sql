create table admin_operation_log
(
    id         serial
        primary key,
    user_id    integer
        constraint fk_admin_oplog_user
            references admin_user,
    username   varchar(100 char)        default ''::varchar,
    action     varchar(50 char),
    resource   varchar(100 char),
    detail     text,
    ip_address varchar(50 char)         default ''::varchar,
    created_at timestamp with time zone default CURRENT_TIMESTAMP
);

comment on table admin_operation_log is '后台操作日志表';

comment on column admin_operation_log.user_id is '操作用户ID';

comment on column admin_operation_log.username is '操作人';

comment on column admin_operation_log.action is '操作类型：create/update/delete';

comment on column admin_operation_log.resource is '操作资源';

comment on column admin_operation_log.detail is '操作详情';

comment on column admin_operation_log.ip_address is 'IP 地址';

comment on column admin_operation_log.created_at is '操作时间';

alter table admin_operation_log
    owner to ybtdata_ts;

INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (1, 3, 'admin', 'update', '管理员', 'admin1', '127.0.0.1', '2026-03-30 11:38:04.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (2, 3, 'admin', 'update', '管理员', '{"action": "编辑", "changes": {"repr": {"old": null, "new": "admin1"}}, "target": "admin1"}', '127.0.0.1', '2026-03-30 11:40:44.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (3, 3, 'admin', 'update', '管理员', '{"action": "编辑", "changes": {"repr": {"old": null, "new": "admin1"}}, "target": "admin1"}', '127.0.0.1', '2026-03-30 11:55:06.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (4, 3, 'admin', 'create', '管理员', '{"action": "新增", "data": {"repr": "admin2"}}', '127.0.0.1', '2026-03-30 11:56:21.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (5, 3, 'admin', 'update', '管理员', '{"action": "编辑", "target": "admin2", "submitted_fields": {"roles": "[]", "username": "admin2", "hashed_password": "******", "email": "admin@example12.com", "is_active": true, "is_superuser": false, "avatar": ""}}', '127.0.0.1', '2026-03-30 11:59:07.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (6, 3, 'admin', 'update', '管理员', '{"action": "编辑", "target": "admin2", "submitted_fields": {"roles": "[]", "username": "admin2", "hashed_password": "******", "email": "admin@example12.com", "is_active": true, "is_superuser": true, "avatar": ""}}', '127.0.0.1', '2026-03-30 12:00:29.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (7, 3, 'admin', 'update', '管理员', '{"action": "编辑", "target": "admin2", "changes": {"username": {"old": "admin2", "new": null}, "updated_at": {"old": "2026-03-30T12:00:29", "new": null}, "email": {"old": "admin@example12.com", "new": null}, "hashed_password": {"old": "******", "new": null}, "repr": {"old": null, "new": "admin2"}, "created_at": {"old": "2026-03-30T11:56:21", "new": null}, "is_superuser": {"old": true, "new": null}, "is_active": {"old": true, "new": null}, "id": {"old": 5, "new": null}}}}', '127.0.0.1', '2026-03-30 13:55:20.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (8, 3, 'admin', 'update', '管理员', '{"action": "编辑", "target": "admin2", "changes": {"email": {"old": "admin@example123.com", "new": "admin@example1234.com"}, "updated_at": {"old": "2026-03-30T13:55:20", "new": "2026-03-30T14:00:28"}}}', '127.0.0.1', '2026-03-30 14:00:28.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (9, 3, 'admin', 'update', '角色', '{"action": "编辑", "target": "管理员", "changes": {"description": {"old": "", "new": null}}}', '127.0.0.1', '2026-03-31 14:01:46.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (10, 3, 'admin', 'update', '角色', '{"action": "编辑", "target": "系统管理员", "changes": {"name": {"old": "管理员", "new": "系统管理员"}}}', '127.0.0.1', '2026-03-31 14:02:16.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (11, 3, 'admin', 'create', '权限', '{"action": "新增", "data": {"id": 1, "name": "最高权限", "code": "super", "description": "", "created_at": "2026-03-31T14:04:59"}}', '127.0.0.1', '2026-03-31 14:04:59.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (12, 3, 'admin', 'create', '菜单', '{"action": "新增", "data": {"id": 1, "name": "根路径", "icon": "", "path": "/admin/", "parent_id": null, "sort_order": 0, "is_visible": true, "created_at": "2026-03-31T14:13:28"}}', '127.0.0.1', '2026-03-31 14:13:28.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (13, 3, 'admin', 'update', '菜单', '{"action": "编辑", "target": "根路径", "changes": {"icon": {"old": "", "new": null}}}', '127.0.0.1', '2026-03-31 14:15:22.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (14, 3, 'admin', 'create', '权限', '{"action": "新增", "data": {"id": 2, "name": "总公司权限", "code": "headOffice", "description": "", "created_at": "2026-03-31T14:16:54"}}', '127.0.0.1', '2026-03-31 14:16:54.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (15, 3, 'admin', 'create', '角色', '{"action": "新增", "data": {"id": 2, "name": "总公司管理员", "code": "headAdmin", "description": "", "is_active": true, "created_at": "2026-03-31T14:17:55"}}', '127.0.0.1', '2026-03-31 14:17:55.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (16, 3, 'admin', 'update', '角色', '{"action": "编辑", "target": "总公司管理员", "changes": {"description": {"old": "", "new": null}}}', '127.0.0.1', '2026-03-31 14:18:18.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (17, 2, 'yatming', 'create', '菜单', '{"action": "新增", "data": {"id": 2, "name": "管理员", "icon": "", "path": "", "parent_id": 1, "sort_order": 0, "is_visible": true, "created_at": "2026-03-31T14:24:55"}}', '127.0.0.1', '2026-03-31 14:24:55.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (18, 2, 'yatming', 'update', '菜单', '{"action": "编辑", "target": "管理员管理", "changes": {"name": {"old": "管理员", "new": "管理员管理"}, "icon": {"old": "", "new": null}, "path": {"old": "", "new": null}}}', '127.0.0.1', '2026-03-31 14:28:47.000000 +00:00');
INSERT INTO newybt.admin_operation_log ("ID", "USER_ID", "USERNAME", "ACTION", "RESOURCE", "DETAIL", "IP_ADDRESS", "CREATED_AT") VALUES (19, 2, 'yatming', 'update', '菜单', '{"action": "编辑", "target": "管理员管理", "changes": {"path": {"old": null, "new": "/admin/admin-user/list"}}}', '127.0.0.1', '2026-03-31 14:29:16.000000 +00:00');
