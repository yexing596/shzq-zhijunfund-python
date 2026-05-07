create table zhijunfund.fund_company_size
(
    id                bigint auto_increment comment 'id'
        primary key,
    InvestAdvisorCode int                                 not null,
    EndDate           datetime                            not null comment '交易日',
    first_class_type  varchar(40)                         not null,
    NV                decimal(18, 9)                      null comment '规模(亿元)',
    rank_num          int                                 null comment '排名分子',
    all_num           int                                 null comment '排名分母',
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint Company_EndDate_Type
        unique (InvestAdvisorCode, EndDate, first_class_type),
    constraint JSID
        unique (jsid)
);

create index InvestAdvisorCode
    on zhijunfund.fund_company_size (InvestAdvisorCode);
