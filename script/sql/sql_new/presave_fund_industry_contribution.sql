create table zhijunfund.presave_fund_industry_contribution
(
    id                   bigint auto_increment comment 'ID'
        primary key,
    innercode            int                                 not null,
    end_date             datetime                            not null,
    industry             varchar(100)                        not null comment '行业名称',
    industry_standard    int                                 not null comment '行业分类标准',
    interval_return      decimal(18, 10)                     null comment '区间收益',
    interval_return_rank varchar(20)                         null comment '区间收益排名',
    period               tinyint(3)                          not null comment '近x年',
    fund_type            int                                 null comment '基金类型',
    update_time          timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                 bigint                              not null,
    constraint Code_Date_Industry_Standard_Period
        unique (innercode, end_date, industry, industry_standard, period),
    constraint JSID
        unique (jsid)
);
