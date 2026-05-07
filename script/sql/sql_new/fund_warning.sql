create table zhijunfund.fund_warning
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   int(10)                             not null,
    Start_Date  datetime                            not null,
    End_Date    datetime                            not null,
    event       int(5)                              not null,
    description varchar(200)                        null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, Start_Date, event),
    constraint JSID
        unique (jsid)
);

create index End_Date
    on zhijunfund.fund_warning (End_Date);

create index InnerCode_2
    on zhijunfund.fund_warning (InnerCode);
