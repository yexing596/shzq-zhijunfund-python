create table zhijunfund.mf_return_risk_rank
(
    id                    bigint auto_increment comment 'id'
        primary key,
    secucode              varchar(30)                         not null comment '基金交易代码',
    end_date              datetime                            not null comment '日期',
    interval_return       decimal(18, 6)                      null comment '区间收益率',
    return_rank_by_market decimal(18, 6)                      null comment '全市场收益排序',
    return_rank_by_type   decimal(18, 6)                      null comment '同类型收益排序',
    volatility            decimal(18, 6)                      null comment '年化波动率',
    risk_rank_by_market   decimal(18, 6)                      null comment '全市场风险排序',
    risk_rank_by_type     decimal(18, 6)                      null comment '同类型风险排序',
    period                varchar(30)                         null comment '时间区间',
    update_time           timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                  bigint                              not null,
    constraint Code_Period
        unique (secucode, period),
    constraint JSID
        unique (jsid)
);

create index Code_Index
    on zhijunfund.mf_return_risk_rank (secucode);
