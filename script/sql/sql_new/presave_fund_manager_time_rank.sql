create table zhijunfund.presave_fund_manager_time_rank
(
    id                 bigint auto_increment comment 'id'
        primary key,
    PersonalCode       int                                 not null,
    ChineseName        varchar(30)                         not null comment '基金经理姓名',
    end_date           datetime                            not null,
    ExperienceTime     int(10)                             null,
    ManagementTime     int(10)                             null,
    ExperienceTimeRank int(10)                             null,
    ManagementTimeRank int(10)                             null,
    total_manager      int(10)                             null,
    update_time        timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid               bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint PersonalCode_Name_date
        unique (PersonalCode, ChineseName, end_date)
);
