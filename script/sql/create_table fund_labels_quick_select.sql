create table fund_labels_quick_select
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   int(10)                             not null,
    SecuCode    varchar(10)                         not null,
    EndDate     datetime                            not null,
    label       varchar(100)                        not null,
    type        varchar(10)                         not null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, SecuCode, EndDate, label),
    constraint jsid
        unique (jsid)
);

create table good_fund_pools_rev
(
    id          int auto_increment comment 'id'
        primary key,
    TradingDay  datetime                            not null comment '交易日',
    type        varchar(10)                         not null comment '类型',
    chg         decimal(8, 6)                       null comment '收益率',
    update_time timestamp default CURRENT_TIMESTAMP null on update CURRENT_TIMESTAMP comment '更新时间',
    constraint index_return_unique_key
        unique (type, TradingDay)
);

ALTER TABLE mf_interval_return_1
    ADD        interval_return_all    decimal(10, 6)
