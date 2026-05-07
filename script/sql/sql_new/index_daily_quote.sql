create table zhijunfund.index_daily_quote
(
    id            bigint auto_increment comment 'ID'
        primary key,
    end_date      datetime                            not null comment '日期',
    index_code    varchar(30)                         not null comment '指数代码',
    open          decimal(19, 4)                      null comment '今开盘(元/点)',
    high          decimal(19, 4)                      null comment '最高价(元/点)',
    low           decimal(19, 4)                      null comment '最低价(元/点)',
    close         decimal(19, 10)                     null comment '收盘价(元/点)',
    preclose      decimal(19, 10)                     null comment '昨收盘(元/点)',
    volume        decimal(19, 2)                      null comment '成交量(股/份/元)',
    amount        decimal(19, 4)                      null comment '成交金额(元)',
    negotiable_mv decimal(19, 4)                      null comment '流通市值',
    growth        decimal(19, 4)                      null comment '涨跌',
    growth_rate   decimal(18, 10)                     null comment '涨幅',
    change_range  decimal(18, 6)                      null comment '振幅',
    ma5           decimal(19, 4)                      null comment '5日均值',
    ma10          decimal(19, 4)                      null comment '10日均值',
    ma20          decimal(19, 4)                      null comment '20日均值',
    update_time   timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid          bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint date_code
        unique (end_date, index_code)
);

create index Code
    on zhijunfund.index_daily_quote (index_code);
