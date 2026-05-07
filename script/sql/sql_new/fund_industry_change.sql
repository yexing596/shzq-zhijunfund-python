create table zhijunfund.fund_industry_change
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   bigint                              not null,
    ReportDate  datetime                            not null,
    industry    varchar(100)                        not null,
    ratio       decimal(8, 6)                       not null,
    if_stock    tinyint                             not null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, ReportDate, industry, if_stock),
    constraint JSID
        unique (jsid)
);
