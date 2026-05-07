create table zhijunfund.fund_style_squared_up_all_stock
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   int                                 not null,
    SecuCode    varchar(10)                         not null,
    MainCode    varchar(10)                         not null,
    EndDate     datetime                            not null,
    Style       varchar(100)                        null,
    Ratio       decimal(8, 6)                       null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, EndDate, Style),
    constraint JSID
        unique (jsid)
);
d
create index InnerCode_2
    on zhijunfund.fund_style_squared_up_all_stock (InnerCode);

create index SecuCode
    on zhijunfund.fund_style_squared_up_all_stock (SecuCode);
