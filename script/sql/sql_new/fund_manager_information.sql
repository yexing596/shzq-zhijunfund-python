create table zhijunfund.fund_manager_information
(
    id                     bigint auto_increment comment 'id'
        primary key,
    PersonalCode           int                                 not null,
    ChineseName            varchar(50)                         not null,
    Gender                 tinyint                             null,
    Education              tinyint                             null,
    ExperienceTime         int(10)                             null,
    company                varchar(500)                        null,
    company_simple         varchar(500)                        null,
    company_code           varchar(50)                         null,
    funds_under_management int(10)                             null,
    funds_in_total         int(10)                             null,
    represent_fund         varchar(50)                         null,
    career_annual_return   decimal(15, 6)                      null,
    base_annual_return     decimal(8, 6)                       null,
    size                   decimal(19, 5)                      null,
    size_no_MF             decimal(19, 5)                      null,
    Background             text                                null,
    ListedState            tinyint                             not null,
    update_time            timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                   bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint PersonalCode
        unique (PersonalCode)
);
