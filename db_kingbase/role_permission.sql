create table role_permission
(
    role_id       integer not null
        constraint fk_rp_role
            references admin_role
            on delete cascade,
    permission_id integer not null
        constraint fk_rp_perm
            references admin_permission
            on delete cascade,
    primary key (role_id, permission_id)
);

comment on table role_permission is '后台角色权限关联表';

alter table role_permission
    owner to ybtdata_ts;

INSERT INTO newybt.role_permission ("ROLE_ID", "PERMISSION_ID") VALUES (1, 1);
INSERT INTO newybt.role_permission ("ROLE_ID", "PERMISSION_ID") VALUES (2, 2);
