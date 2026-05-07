create table zhijunfund.fund_class_index
(
    id             bigint auto_increment comment 'id'
        primary key,
    class_type     varchar(100)                        not null,
    class_code     int                                 not null,
    TradingDay     datetime                            not null,
    unit_return    decimal(18, 6)                       null,
    cum_return     decimal(18, 6)                       null,
    complex_return decimal(18, 6)                       null,
    update_time    timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid           bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint class_code
        unique (class_code, TradingDay)
);
