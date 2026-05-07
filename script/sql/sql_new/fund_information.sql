create table zhijunfund.fund_information
(
    id                   bigint auto_increment comment 'id'
        primary key,
    InnerCode            int                                 not null,
    SecuCode             varchar(10)                         not null,
    ChiName              varchar(100)                        not null,
    ChiNameAbbr          varchar(100)                        not null,
    MainCode             varchar(10)                         not null,
    StartDate            datetime                            null,
    PerformanceBenchMark varchar(500)                        null,
    Pinyin               varchar(100)                        not null,
    OperateType          int(10)                             null,
    FundNature           int(10)                             null,
    FundTypeCode         int(10)                             null,
    FundTypeCode_ZJ      int(10)                             null,
    ReturnType           tinyint                             null,
    company_code         int                                 null,
    company              varchar(100)                        null,
    manager              varchar(100)                        null,
    ListedState          tinyint                             null,
    Duration             int(6)                              null,
    size                 decimal(19, 4)                      null,
    InstitutionHoldRatio decimal(9, 6)                       null,
    IndividualHoldRatio  decimal(9, 6)                       null,
    bond_ratio           decimal(9, 6)                       null,
    stock_ratio          decimal(9, 6)                       null,
    update_time          timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                 bigint                              not null,
    IssueState           int(10)                             null,
    is_new               int(4)                              null,
    constraint InnerCode
        unique (InnerCode, SecuCode),
    constraint JSID
        unique (jsid)
);


create index ListedState
    on zhijunfund.fund_information (ListedState);
