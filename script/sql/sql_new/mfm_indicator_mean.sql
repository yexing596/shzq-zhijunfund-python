create table zhijunfund.mfm_indicator_mean
(
    id               bigint auto_increment comment 'ID'
        primary key,
    manager_type     tinyint                             null comment '基金经理类型',
    end_date         datetime                            not null comment '日期',
    interval_return  decimal(18, 6)                      null comment '区间收益率',
    annual_return    decimal(18, 6)                      null comment '年化收益率',
    ex_annual_return decimal(18, 6)                      null comment '超额年化收益率',
    maximum_drawdown decimal(18, 6)                      null comment '最大回撤',
    maximum_return   decimal(18, 6)                      null comment '最大收益',
    sharpe           decimal(18, 6)                      null comment '夏普比率',
    volatility       decimal(18, 6)                      null comment '年化波动率',
    period           varchar(30)                         null comment '时间区间',
    update_time      timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid             bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint Managertype_Date_Period
        unique (manager_type, end_date, period)
);

create index Managertype_Date_Index
    on zhijunfund.mfm_indicator_mean (manager_type, end_date);
