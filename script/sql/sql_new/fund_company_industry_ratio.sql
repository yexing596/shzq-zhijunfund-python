create table zhijunfund.fund_company_industry_ratio
(
    id                bigint auto_increment comment 'id'
        primary key,
    InvestAdvisorCode int                                 not null,
    EndDate           datetime                            not null comment '交易日',
    Industry          varchar(40)                         not null,
    ratio             decimal(10, 6)                      not null,
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint Company_EndDate_Industry
        unique (InvestAdvisorCode, EndDate, Industry),
    constraint JSID
        unique (jsid)
);

create index InvestAdvisorCode
    on zhijunfund.fund_company_industry_ratio (InvestAdvisorCode);
