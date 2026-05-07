create table zhijunfund.fund_scenario_stats
(
    id                  bigint auto_increment comment 'id'
        primary key,
    innercode           int                                 not null,
    bull                varchar(10)                         null,
    bear                varchar(10)                         null,
    big                 varchar(10)                         null,
    small               varchar(10)                         null,
    value               varchar(10)                         null,
    growth              varchar(10)                         null,
    market_capture_up   decimal(10, 6)                      null,
    market_capture_down decimal(10, 6)                      null,
    big_capture_up      decimal(10, 6)                      null,
    big_capture_down    decimal(10, 6)                      null,
    small_capture_up    decimal(10, 6)                      null,
    small_capture_down  decimal(10, 6)                      null,
    value_capture_up    decimal(10, 6)                      null,
    value_capture_down  decimal(10, 6)                      null,
    growth_capture_up   decimal(10, 6)                      null,
    growth_capture_down decimal(10, 6)                      null,
    update_time         timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                bigint                              not null,
    constraint innercode
        unique (innercode),
    constraint jsid
        unique (jsid)
);
