create table zhijunfund.good_fund_pools_rev
(
    id          int auto_increment comment 'id'
        primary key,
    TradingDay  datetime                            not null comment '交易日',
    type        varchar(10)                         not null comment '类型',
    chg         decimal(8, 6)                       null comment '收益率',
    update_time timestamp default CURRENT_TIMESTAMP null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint(30)                          null,
    constraint index_return_unique_key
        unique (type, TradingDay)
);
