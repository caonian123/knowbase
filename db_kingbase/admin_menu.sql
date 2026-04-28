create table admin_menu
(
    id         serial
        primary key,
    name       varchar(100 char) not null,
    icon       varchar(100 char)        default ''::varchar,
    path       varchar(255 char)        default ''::varchar,
    parent_id  integer
        constraint fk_admin_menu_parent
            references admin_menu,
    sort_order integer                  default 0,
    is_visible boolean                  default true,
    created_at timestamp with time zone default CURRENT_TIMESTAMP
);

comment on table admin_menu is '后台菜单表（自关联树形结构）';

comment on column admin_menu.name is '菜单名称';

comment on column admin_menu.icon is '图标';

comment on column admin_menu.path is '路由路径';

comment on column admin_menu.parent_id is '父菜单ID';

comment on column admin_menu.sort_order is '排序';

comment on column admin_menu.is_visible is '是否可见';

alter table admin_menu
    owner to ybtdata_ts;

INSERT INTO newybt.admin_menu ("ID", "NAME", "ICON", "PATH", "PARENT_ID", "SORT_ORDER", "IS_VISIBLE", "CREATED_AT") VALUES (1, '根路径', null, '/admin/', 2, 0, true, '2026-03-31 14:13:28.000000 +00:00');
INSERT INTO newybt.admin_menu ("ID", "NAME", "ICON", "PATH", "PARENT_ID", "SORT_ORDER", "IS_VISIBLE", "CREATED_AT") VALUES (2, '管理员管理', null, '/admin/admin-user/list', 1, 0, true, '2026-03-31 14:24:55.000000 +00:00');
