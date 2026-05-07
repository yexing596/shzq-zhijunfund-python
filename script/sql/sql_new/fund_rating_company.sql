create table zhijunfund.fund_rating_company
(
    id             bigint auto_increment comment 'id'
        primary key,
    company_code   int                                 not null,
    company        varchar(100)                        not null,
    company_simple varchar(50)                         not null,
    first_letter   varchar(4)                          not null,
    update_time    timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid           bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint company_code
        unique (company_code)
);

create index company_code
    on zhijunfund.fund_rating_company (company_code);
