create table staff_oa
(
    uid                   serial
        primary key,
    id                    varchar(32 char)            not null,
    lunid                 varchar(32 char)            not null,
    name                  varchar(30 char)            not null,
    type                  varchar(10 char)            not null,
    no                    varchar(32 char),
    position              varchar(32 char),
    order_by              varchar(10 char),
    keyword               varchar(32 char),
    memo                  varchar(256 char),
    is_available          integer           default 1 not null,
    parent                varchar(32 char),
    this_leader           varchar(32 char),
    super_leader          varchar(32 char),
    members               bytea,
    persons               varchar(4096 char),
    posts                 varchar(4096 char),
    login_name            varchar(30 char),
    password              varchar(255 char),
    mobile_no             varchar(11 char)  default ''::varchar,
    email                 varchar(50 char),
    attendance_cardnumber varchar(20 char),
    custom_props          varchar(255 char),
    ctime                 timestamp,
    utime                 timestamp,
    hierarchy_id          varchar(255 char),
    lang_props            varchar(255 char),
    is_del                integer           default 0 not null,
    alter_time            varchar(32 char),
    parse_dept            varchar(256 char) default ''::varchar,
    department_id         integer
        constraint fk_staff_dept
            references department
);

comment on table staff_oa is '通讯录/员工表（映射已有外部表）';

comment on column staff_oa.uid is '主键';

comment on column staff_oa.id is '唯一标识';

comment on column staff_oa.lunid is '数据主键标识';

comment on column staff_oa.name is '姓名';

comment on column staff_oa.type is '组织架构类型：org/dept/group/post/person';

comment on column staff_oa.no is '工号';

comment on column staff_oa.position is '公司职务';

comment on column staff_oa.order_by is '排序号';

comment on column staff_oa.keyword is '关键字';

comment on column staff_oa.memo is '说明';

comment on column staff_oa.is_available is '是否有效：1在职 0离职';

comment on column staff_oa.parent is '父部门';

comment on column staff_oa.this_leader is '部门领导';

comment on column staff_oa.super_leader is '上级领导';

comment on column staff_oa.members is '成员';

comment on column staff_oa.persons is '包含人员';

comment on column staff_oa.posts is '所属岗位';

comment on column staff_oa.login_name is '登录名';

comment on column staff_oa.password is '密码';

comment on column staff_oa.mobile_no is '手机号';

comment on column staff_oa.email is '邮箱';

comment on column staff_oa.attendance_cardnumber is '考勤号';

comment on column staff_oa.custom_props is '自定义属性JSON';

comment on column staff_oa.ctime is '创建时间';

comment on column staff_oa.utime is '更新时间';

comment on column staff_oa.is_del is '是否删除：0否 1是';

comment on column staff_oa.parse_dept is '解析后的组织架构';

comment on column staff_oa.department_id is '所属部门ID';

alter table staff_oa
    owner to ybtdata_ts;

INSERT INTO newybt.staff_oa ("UID", "ID", "LUNID", "NAME", "TYPE", "NO", "POSITION", "ORDER_BY", "KEYWORD", "MEMO", "IS_AVAILABLE", "PARENT", "THIS_LEADER", "SUPER_LEADER", "MEMBERS", "PERSONS", "POSTS", "LOGIN_NAME", "PASSWORD", "MOBILE_NO", "EMAIL", "ATTENDANCE_CARDNUMBER", "CUSTOM_PROPS", "CTIME", "UTIME", "HIERARCHY_ID", "LANG_PROPS", "IS_DEL", "ALTER_TIME", "PARSE_DEPT", "DEPARTMENT_ID") VALUES (6, 'dc0bf5d45797449fb4518babf8dae313', '558aaf7947f44164af7d6952cd08b2a9', '测试员工_8c147081', 'person', 'EMP_8c147081', '高级工程师', null, null, '自动化测试创建', 0, null, null, null, null, null, null, 'test_8c147081', null, '13800138000', 'test_8c147081@example.com', null, null, '2026-04-27 20:17:40.619277', '2026-04-27 20:17:41.494591', null, null, 1, null, '', null);
INSERT INTO newybt.staff_oa ("UID", "ID", "LUNID", "NAME", "TYPE", "NO", "POSITION", "ORDER_BY", "KEYWORD", "MEMO", "IS_AVAILABLE", "PARENT", "THIS_LEADER", "SUPER_LEADER", "MEMBERS", "PERSONS", "POSTS", "LOGIN_NAME", "PASSWORD", "MOBILE_NO", "EMAIL", "ATTENDANCE_CARDNUMBER", "CUSTOM_PROPS", "CTIME", "UTIME", "HIERARCHY_ID", "LANG_PROPS", "IS_DEL", "ALTER_TIME", "PARSE_DEPT", "DEPARTMENT_ID") VALUES (1, 'e41836dff9da4217a0f2a9191ac10e0b', '5a09dec278e848428bb9376c919c947d', '测试员工_e61b45bc', 'person', 'EMP_e61b45bc', '高级工程师', null, null, '自动化测试创建', 0, null, null, null, null, null, null, 'test_e61b45bc', null, '13800138000', 'test_e61b45bc@example.com', null, null, '2026-04-27 14:36:27.443379', '2026-04-27 14:36:28.540510', null, null, 1, null, '', null);
INSERT INTO newybt.staff_oa ("UID", "ID", "LUNID", "NAME", "TYPE", "NO", "POSITION", "ORDER_BY", "KEYWORD", "MEMO", "IS_AVAILABLE", "PARENT", "THIS_LEADER", "SUPER_LEADER", "MEMBERS", "PERSONS", "POSTS", "LOGIN_NAME", "PASSWORD", "MOBILE_NO", "EMAIL", "ATTENDANCE_CARDNUMBER", "CUSTOM_PROPS", "CTIME", "UTIME", "HIERARCHY_ID", "LANG_PROPS", "IS_DEL", "ALTER_TIME", "PARSE_DEPT", "DEPARTMENT_ID") VALUES (2, '29a31b90c76d4f2eabcaf9bdbb396808', 'd17cf51265f94bc789fd8df9be2c6519', '测试员工_deb659df', 'person', 'EMP_deb659df', '高级工程师', null, null, '自动化测试创建', 0, null, null, null, null, null, null, 'test_deb659df', null, '13800138000', 'test_deb659df@example.com', null, null, '2026-04-27 17:47:12.837938', '2026-04-27 17:47:14.174456', null, null, 1, null, '', null);
INSERT INTO newybt.staff_oa ("UID", "ID", "LUNID", "NAME", "TYPE", "NO", "POSITION", "ORDER_BY", "KEYWORD", "MEMO", "IS_AVAILABLE", "PARENT", "THIS_LEADER", "SUPER_LEADER", "MEMBERS", "PERSONS", "POSTS", "LOGIN_NAME", "PASSWORD", "MOBILE_NO", "EMAIL", "ATTENDANCE_CARDNUMBER", "CUSTOM_PROPS", "CTIME", "UTIME", "HIERARCHY_ID", "LANG_PROPS", "IS_DEL", "ALTER_TIME", "PARSE_DEPT", "DEPARTMENT_ID") VALUES (3, 'da6282bb7c85498abab182d7f8ac4266', '2ba021b12d124d8599b1261153539702', '测试员工_f0134ecd', 'person', 'EMP_f0134ecd', '高级工程师', null, null, '自动化测试创建', 0, null, null, null, null, null, null, 'test_f0134ecd', null, '13800138000', 'test_f0134ecd@example.com', null, null, '2026-04-27 19:57:08.654124', '2026-04-27 19:57:09.640781', null, null, 1, null, '', null);
INSERT INTO newybt.staff_oa ("UID", "ID", "LUNID", "NAME", "TYPE", "NO", "POSITION", "ORDER_BY", "KEYWORD", "MEMO", "IS_AVAILABLE", "PARENT", "THIS_LEADER", "SUPER_LEADER", "MEMBERS", "PERSONS", "POSTS", "LOGIN_NAME", "PASSWORD", "MOBILE_NO", "EMAIL", "ATTENDANCE_CARDNUMBER", "CUSTOM_PROPS", "CTIME", "UTIME", "HIERARCHY_ID", "LANG_PROPS", "IS_DEL", "ALTER_TIME", "PARSE_DEPT", "DEPARTMENT_ID") VALUES (4, 'a6878016214546ecabda24c9e1b058f2', '63c6ad44b50d443e91b99a554188fb78', '测试员工_8d0c2778', 'person', 'EMP_8d0c2778', '高级工程师', null, null, '自动化测试创建', 0, null, null, null, null, null, null, 'test_8d0c2778', null, '13800138000', 'test_8d0c2778@example.com', null, null, '2026-04-27 19:58:30.655366', '2026-04-27 19:58:31.173658', null, null, 1, null, '', null);
INSERT INTO newybt.staff_oa ("UID", "ID", "LUNID", "NAME", "TYPE", "NO", "POSITION", "ORDER_BY", "KEYWORD", "MEMO", "IS_AVAILABLE", "PARENT", "THIS_LEADER", "SUPER_LEADER", "MEMBERS", "PERSONS", "POSTS", "LOGIN_NAME", "PASSWORD", "MOBILE_NO", "EMAIL", "ATTENDANCE_CARDNUMBER", "CUSTOM_PROPS", "CTIME", "UTIME", "HIERARCHY_ID", "LANG_PROPS", "IS_DEL", "ALTER_TIME", "PARSE_DEPT", "DEPARTMENT_ID") VALUES (5, '6b341bdadb6246fab545068e2d4f8f99', '4d68467493c8461b83195785fe5c6e34', '测试员工_a2a92b68', 'person', 'EMP_a2a92b68', '高级工程师', null, null, '自动化测试创建', 0, null, null, null, null, null, null, 'test_a2a92b68', null, '13800138000', 'test_a2a92b68@example.com', null, null, '2026-04-27 20:13:13.388036', '2026-04-27 20:13:16.342424', null, null, 1, null, '', null);
