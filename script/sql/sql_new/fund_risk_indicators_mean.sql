create table zhijunfund.fund_risk_indicators_mean
(
    id               bigint auto_increment comment 'id'
        primary key,
    EndDate          datetime                            not null,
    fund_type        varchar(100)                        not null,
    alpha            decimal(18, 6)                      null,
    beta             decimal(18, 6)                      null,
    maximum_drawdown decimal(18, 6)                      null,
    volatility       decimal(18, 6)                      null,
    sharpe           decimal(18, 6)                      null,
    period           varchar(10)                         not null,
    update_time      timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid             bigint                              not null,
    constraint EndDate
        unique (EndDate, fund_type, period),
    constraint JSID
        unique (jsid)
);
