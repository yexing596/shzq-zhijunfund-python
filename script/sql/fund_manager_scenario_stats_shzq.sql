create table zhijunfund.fund_manager_scenario_stats_shzq
(
    id                  bigint auto_increment comment 'id'
        primary key,
    PersonalCode        int                                 not null,
    end_date            datetime                            null             comment '截止日期',
    manager_type        int(4)                              null             comment '基金经理类型',
    bull                varchar(10)                         null,
    bear                varchar(10)                         null,
    big                 varchar(10)                         null,
    small               varchar(10)                         null,
    value               varchar(10)                         null,
    growth              varchar(10)                         null,
    market_capture_up   decimal(8, 6)                       null,
    market_capture_down decimal(8, 6)                       null,
    big_capture_up      decimal(8, 6)                       null,
    big_capture_down    decimal(8, 6)                       null,
    small_capture_up    decimal(8, 6)                       null,
    small_capture_down  decimal(8, 6)                       null,
    value_capture_up    decimal(8, 6)                       null,
    value_capture_down  decimal(8, 6)                       null,
    growth_capture_up   decimal(8, 6)                       null,
    growth_capture_down decimal(8, 6)                       null,
    update_time         timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                bigint                              not null,
    constraint PersonalCode_Type
        unique (PersonalCode, manager_type),
    constraint jsid
        unique (jsid)
);


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('fund_manager_scenario_stats_shzq', 1, 1, 1000, 0, now(), NULL);
