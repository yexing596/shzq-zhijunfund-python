create table zhijunfund.stock_warning
(
    id          bigint auto_increment comment 'id'
        primary key,
    code        varchar(10)                         not null,
    Start_Date  datetime                            not null,
    End_Date    datetime                            not null,
    event       int(5)                              not null,
    description varchar(200)                        null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint code
        unique (code, Start_Date, event)
);

create index End_Date
    on zhijunfund.stock_warning (End_Date);

create index code_2
    on zhijunfund.stock_warning (code);
