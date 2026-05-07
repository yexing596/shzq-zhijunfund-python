create table zhijunfund.presave_fund_factor_attribution
(
    id          bigint auto_increment comment 'ID'
        primary key,
    innercode   int                                 not null,
    end_date    datetime                            not null,
    factor      varchar(100)                        not null comment '因子名称',
    factor_type varchar(100)                        not null comment '因子分类',
    ret         decimal(18, 10)                     null comment '因子收益',
    ret_rank    varchar(20)                         null comment '因子收益排名',
    period      tinyint(3)                          not null comment '近x年',
    fund_type   int                                 null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint Code_Date_Factor_Type_Period
        unique (innercode, end_date, factor, factor_type, period),
    constraint JSID
        unique (jsid)
);
