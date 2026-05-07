create table zhijunfund.fund_rating_portfolio_analysis
(
    id                  bigint auto_increment comment 'id'
        primary key,
    InnerCode           int                                 not null,
    SecuCode            varchar(10)                         not null,
    ReportDate          datetime                            not null,
    stock_CRn           decimal(8, 6)                       null,
    stock_CRn_std       decimal(8, 6)                       null,
    industry_CRn        decimal(8, 6)                       null,
    industry_CRn_std    decimal(8, 6)                       null,
    industry_1          varchar(100)                        null,
    industry_2          varchar(100)                        null,
    industry_3          varchar(100)                        null,
    industry_in_NV_1    decimal(8, 6)                       null,
    industry_in_NV_2    decimal(8, 6)                       null,
    industry_in_NV_3    decimal(8, 6)                       null,
    stock_1             varchar(6)                          null,
    stock_2             varchar(6)                          null,
    stock_3             varchar(6)                          null,
    stock_in_NV_1       decimal(8, 6)                       null,
    stock_in_NV_2       decimal(8, 6)                       null,
    stock_in_NV_3       decimal(8, 6)                       null,
    turnover            decimal(8, 6)                       null,
    turnover_std        decimal(8, 6)                       null,
    holding_time        decimal(8, 6)                       null,
    stock_all_in_NV     decimal(8, 6)                       null,
    stock_all_in_NV_std decimal(8, 6)                       null,
    bond_all_in_NV      decimal(8, 6)                       null,
    bond_all_in_NV_std  decimal(8, 6)                       null,
    period              tinyint                             not null,
    update_time         timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                bigint                              not null,
    constraint InnerCode
        unique (InnerCode, SecuCode, ReportDate, period),
    constraint JSID
        unique (jsid)
);

create index InnerCode
    on zhijunfund.fund_rating_portfolio_analysis (InnerCode);

create index SecuCode
    on zhijunfund.fund_rating_portfolio_analysis (SecuCode);
