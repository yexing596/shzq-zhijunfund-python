create table zhijunfund.fund_manager_radar_chart
(
    id                          bigint auto_increment comment 'id'
        primary key,
    PersonalCode                bigint                              not null,
    TradingDay                  datetime                            not null,
    sharpe_percentile           decimal(8, 6)                       not null,
    maximum_drawdown_percentile decimal(8, 6)                       not null,
    ex_annual_return_percentile decimal(8, 6)                       not null,
    down_std_percentile         decimal(8, 6)                       not null,
    delta_percentile            decimal(8, 6)                       not null,
    period                      tinyint                             not null,
    update_time                 timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                        bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint PersonalCode
        unique (PersonalCode, TradingDay, period)
);
