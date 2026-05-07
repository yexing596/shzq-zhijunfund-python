create table zhijunfund.mf_ex_annual_return_1
(
    id                    bigint auto_increment comment 'id'
        primary key,
    InnerCode             int                                 not null,
    SecuCode              varchar(30)                         not null,
    EndDate               datetime                            not null,
    ex_annual_return_1    decimal(18, 6)                      null,
    ex_annual_return_3    decimal(18, 6)                      null,
    ex_annual_return_6    decimal(18, 6)                      null,
    ex_annual_return_12   decimal(18, 6)                      null,
    ex_annual_return_24   decimal(18, 6)                      null,
    ex_annual_return_36   decimal(18, 6)                      null,
    ex_annual_return_60   decimal(18, 6)                      null,
    rank_1                int(10)                             null,
    rank_3                int(10)                             null,
    rank_6                int(10)                             null,
    rank_12               int(10)                             null,
    rank_24               int(10)                             null,
    rank_36               int(10)                             null,
    rank_60               int(10)                             null,
    rank_all_num_1        int(10)                             null,
    rank_all_num_3        int(10)                             null,
    rank_all_num_6        int(10)                             null,
    rank_all_num_12       int(10)                             null,
    rank_all_num_24       int(10)                             null,
    rank_all_num_36       int(10)                             null,
    rank_all_num_60       int(10)                             null,
    fund_type             varchar(100)                        not null,
    update_time           timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                  bigint                              not null,
    ex_annual_return_0    decimal(18, 6)                      null,
    rank_0                int(10)                             null,
    rank_all_num_0        int(10)                             null,
    ex_annual_return_0p25 decimal(18, 6)                      null,
    rank_0p25             int(10)                             null,
    rank_all_num_0p25     int(10)                             null,
    constraint InnerCode
        unique (InnerCode, SecuCode, EndDate),
    constraint jsid
        unique (jsid)
);

create index InnerCode_2
    on zhijunfund.mf_ex_annual_return_1 (InnerCode);

create index SecuCode_2
    on zhijunfund.mf_ex_annual_return_1 (SecuCode);
