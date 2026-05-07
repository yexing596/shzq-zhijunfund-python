create table zhijunfund.presave_fund_industry_timing_return
(
    id            bigint auto_increment comment 'id'
        primary key,
    innercode     int                                 not null,
    secucode      varchar(30)                         not null,
    timing_return decimal(10, 6)                      null,
    period        tinyint(3)                          null comment '近x年',
    end_date      datetime                            not null,
    update_time   timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid          bigint                              not null,
    constraint Code_Date_Period
        unique (secucode, end_date, period),
    constraint JSID
        unique (jsid)
);
