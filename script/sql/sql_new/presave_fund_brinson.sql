create table zhijunfund.presave_fund_brinson
(
    id                     bigint auto_increment comment 'ID'
        primary key,
    innercode              int                                 not null,
    end_date               datetime                            not null,
    industry               varchar(100)                        null comment '行业名称',
    industry_standard      int                                 null comment '行业分类标准',
    excess_effect          decimal(18, 10)                     null comment '超额收益',
    allocation_effect      decimal(18, 10)                     null comment '配置效应',
    selection_effect       decimal(18, 10)                     null comment '选股效应',
    period                 tinyint(3)                          null comment '近x年',
    fund_type              int                                 null comment '基金类型',
    excess_effect_rank     varchar(20)                         null comment '超额收益排名',
    allocation_effect_rank varchar(20)                         null comment '配置收益排名',
    selection_effect_rank  varchar(20)                         null comment '选股收益排名',
    update_time            timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                   bigint                              not null,
    constraint Code_Date_Industry_Standard_Period
        unique (innercode, end_date, industry, industry_standard, period),
    constraint JSID
        unique (jsid)
);
