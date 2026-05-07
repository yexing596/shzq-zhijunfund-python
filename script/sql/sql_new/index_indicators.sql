create table zhijunfund.index_indicators
(
    id                 bigint auto_increment comment 'id'
        primary key,
    code               varchar(10)                         not null,
    EndDate            datetime                            not null,
    interval_return    decimal(8, 6)                       null,
    annual_return      decimal(8, 6)                       null,
    ex_annual_return   decimal(8, 6)                       null,
    kurtosis           decimal(8, 6)                       null,
    ex_kurtosis        decimal(8, 6)                       null,
    skewness           decimal(8, 6)                       null,
    ex_skewness        decimal(8, 6)                       null,
    positive_ratio     decimal(8, 6)                       null,
    ex_positive_ratio  decimal(8, 6)                       null,
    volatility         decimal(8, 6)                       null,
    ex_volatility      decimal(8, 6)                       null,
    maximum_drawdown   decimal(8, 6)                       null,
    avg_drawdown       decimal(8, 6)                       null,
    var                decimal(8, 6)                       null,
    down_std           decimal(8, 6)                       null,
    ex_down_std        decimal(8, 6)                       null,
    alpha              decimal(10, 6)                      null,
    beta               decimal(8, 6)                       null,
    sharpe             decimal(8, 6)                       null,
    sortino            decimal(8, 6)                       null,
    information_ratio  decimal(8, 6)                       null,
    return_to_drawdown decimal(8, 6)                       null,
    treynor            decimal(8, 6)                       null,
    period             varchar(10)                         not null,
    update_time        timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid               bigint                              not null,
    constraint EndDate
        unique (EndDate, code, period),
    constraint JSID
        unique (jsid)
);
