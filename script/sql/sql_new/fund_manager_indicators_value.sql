create table zhijunfund.fund_manager_indicators_value
(
    id                bigint auto_increment comment 'id'
        primary key,
    PersonalCode      bigint                              not null,
    Name              varchar(100)                        not null,
    TradingDay        datetime                            not null,
    annual_return     decimal(8, 6)                       null,
    ex_annual_return  decimal(8, 6)                       null,
    positive_ratio    decimal(8, 6)                       null,
    ex_positive_ratio decimal(8, 6)                       null,
    volatility        decimal(8, 6)                       null,
    ex_volatility     decimal(8, 6)                       null,
    kurtosis          decimal(10, 6)                      null,
    ex_kurtosis       decimal(10, 6)                      null,
    skewness          decimal(10, 6)                      null,
    ex_skewness       decimal(10, 6)                      null,
    maximum_drawdown  decimal(8, 6)                       null,
    avg_drawdown      decimal(8, 6)                       null,
    var               decimal(8, 6)                       null,
    down_std          decimal(8, 6)                       null,
    ex_down_std       decimal(8, 6)                       null,
    alpha             decimal(8, 6)                       null,
    beta              decimal(8, 6)                       null,
    sharpe            decimal(10, 6)                      null,
    sortino           decimal(10, 6)                      null,
    ir                decimal(10, 6)                      null,
    rd                decimal(10, 6)                      null,
    treynor           decimal(10, 6)                      null,
    mrar              decimal(10, 6)                      null,
    manager_type      int                                 null,
    period            tinyint                             not null,
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint PersonalCode
        unique (PersonalCode, TradingDay, period, manager_type)
);

create index PersonalCode
    on zhijunfund.fund_manager_indicators_value (PersonalCode);
