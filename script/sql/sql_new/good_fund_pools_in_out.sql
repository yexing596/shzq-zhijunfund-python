create table zhijunfund.good_fund_pools_in_out
(
    id          bigint auto_increment comment 'id'
        primary key,
    in_date     datetime                            not null,
    out_date    datetime                            null,
    InnerCode   int                                 not null,
    SecuCode    varchar(10)                         not null,
    MainCode    varchar(10)                         not null,
    ChiName     varchar(100)                        not null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, SecuCode, in_date),
    constraint JSID
        unique (jsid)
);
