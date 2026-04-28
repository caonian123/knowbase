create table biz_user_role
(
    user_id integer not null
        constraint fk_bur_user
            references account
            on delete cascade,
    role_id integer not null
        constraint fk_bur_role
            references biz_role
            on delete cascade,
    primary key (user_id, role_id)
);

comment on table biz_user_role is '业务用户角色关联表';

alter table biz_user_role
    owner to ybtdata_ts;

INSERT INTO newybt.biz_user_role ("USER_ID", "ROLE_ID") VALUES ('1', 1);
INSERT INTO newybt.biz_user_role ("USER_ID", "ROLE_ID") VALUES ('1', 2);
INSERT INTO newybt.biz_user_role ("USER_ID", "ROLE_ID") VALUES ('2', 2);
