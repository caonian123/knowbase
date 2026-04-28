create table role_menu
(
    role_id integer not null
        constraint fk_rm_role
            references admin_role
            on delete cascade,
    menu_id integer not null
        constraint fk_rm_menu
            references admin_menu
            on delete cascade,
    primary key (role_id, menu_id)
);

comment on table role_menu is '后台角色菜单关联表';

alter table role_menu
    owner to ybtdata_ts;

INSERT INTO newybt.role_menu ("ROLE_ID", "MENU_ID") VALUES (1, 1);
INSERT INTO newybt.role_menu ("ROLE_ID", "MENU_ID") VALUES (2, 1);
INSERT INTO newybt.role_menu ("ROLE_ID", "MENU_ID") VALUES (2, 2);
