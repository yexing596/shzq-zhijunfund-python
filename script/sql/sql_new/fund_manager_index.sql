create table zhijunfund.fund_manager_index
(
    id              bigint auto_increment comment 'id'
        primary key,
    PersonalCode    bigint                              not null,
    Name            varchar(100)                        not null,
    TradingDay      datetime                            not null,
    manager_index_r decimal(8, 6)                       null,
    size            decimal(19, 4)                      null,
    fund_innercode  text                                not null,
    manager_type    int                                 null,
    if_fill         tinyint                             not null,
    update_time     timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid            bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint PersonalCode
        unique (PersonalCode, TradingDay)
);

create index PersonalCode_3
    on zhijunfund.fund_manager_index (PersonalCode);
