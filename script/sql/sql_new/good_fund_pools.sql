create table zhijunfund.good_fund_pools
(
    id          bigint auto_increment comment 'id'
        primary key,
    Version     varchar(20)                         not null,
    Pub_day     datetime                            not null,
    InnerCode   int                                 not null,
    SecuCode    varchar(10)                         not null,
    MainCode    varchar(10)                         not null,
    ChiName     varchar(100)                        not null,
    Stars       tinyint                             null,
    fund_type   text                                not null,
    fund_type_2 text                                null,
    section     text                                null,
    style       text                                null,
    theme       text                                null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, SecuCode, Pub_day),
    constraint JSID
        unique (jsid)
);

create index InnerCode_2
    on zhijunfund.good_fund_pools (InnerCode);
create index SecuCode_2
    on zhijunfund.good_fund_pools (SecuCode);
