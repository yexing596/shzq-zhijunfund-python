create table zhijunfund.fund_company_style_ratio
(
    id                 bigint auto_increment comment 'id'
        primary key,
    InvestAdvisorCode  int                                 not null,
    style_label        varchar(40)                         null,
    ratio              decimal(10, 6)                      null,
    fund_number        int                                 null,
    stars_3            decimal(10, 6)                      null,
    stars_5            decimal(10, 6)                      null,
    interval_return_12 decimal(10, 6)                      null,
    ir_12_rank         decimal(10, 6)                      null,
    sharpe_12          decimal(10, 6)                      null,
    s_12_rank          decimal(10, 6)                      null,
    interval_return_36 decimal(10, 6)                      null,
    ir_36_rank         decimal(10, 6)                      null,
    sharpe_36          decimal(10, 6)                      null,
    s_36_rank          decimal(10, 6)                      null,
    update_time        timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid               bigint                              not null,
    constraint Company_Theme
        unique (InvestAdvisorCode, style_label),
    constraint JSID
        unique (jsid)
);

create index InvestAdvisorCode
    on zhijunfund.fund_company_style_ratio (InvestAdvisorCode);
