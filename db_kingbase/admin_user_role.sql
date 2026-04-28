create table admin_user_role
(
    user_id integer not null
        constraint fk_aur_user
            references admin_user
            on delete cascade,
    role_id integer not null
        constraint fk_aur_role
            references admin_role
            on delete cascade,
    primary key (user_id, role_id)
);

comment on table admin_user_role is '后台用户角色关联表';

alter table admin_user_role
    owner to ybtdata_ts;

INSERT INTO newybt.admin_user_role ("USER_ID", "ROLE_ID") VALUES (1, 1);
INSERT INTO newybt.admin_user_role ("USER_ID", "ROLE_ID") VALUES (2, 1);
INSERT INTO newybt.admin_user_role ("USER_ID", "ROLE_ID") VALUES (3, 1);
INSERT INTO newybt.admin_user_role ("USER_ID", "ROLE_ID") VALUES (5, 1);
INSERT INTO newybt.admin_user_role ("USER_ID", "ROLE_ID") VALUES (2, 2);
