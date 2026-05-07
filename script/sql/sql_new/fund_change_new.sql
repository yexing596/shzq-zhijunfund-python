create table zhijunfund.fund_change_new
(
    id            bigint auto_increment comment 'id'
        primary key,
    InnerCode     int                                 not null,
    LastInnerCode int                                 not null,
    StartDate     datetime                            not null,
    IfJoin        int                                 not null,
    update_time   timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid          bigint                              not null,
    constraint InnerCode
        unique (InnerCode, StartDate),
    constraint JSID
        unique (jsid)
);

create index InnerCode_2
    on zhijunfund.fund_change_new (InnerCode);
