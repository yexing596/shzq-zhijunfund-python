create table zhijunfund.mf_interval_return_1
(
    id                   bigint auto_increment comment 'id'
        primary key,
    InnerCode            int                                 not null,
    SecuCode             varchar(30)                         not null,
    EndDate              datetime                            not null,
    interval_return_1    decimal(18, 6)                      null,
    interval_return_3    decimal(18, 6)                      null,
    interval_return_6    decimal(18, 6)                      null,
    interval_return_12   decimal(18, 6)                      null,
    interval_return_24   decimal(18, 6)                      null,
    interval_return_36   decimal(18, 6)                      null,
    interval_return_60   decimal(18, 6)                      null,
    rank_1               int(10)                             null,
    rank_3               int(10)                             null,
    rank_6               int(10)                             null,
    rank_12              int(10)                             null,
    rank_24              int(10)                             null,
    rank_36              int(10)                             null,
    rank_60              int(10)                             null,
    rank_all_num_1       int(10)                             null,
    rank_all_num_3       int(10)                             null,
    rank_all_num_6       int(10)                             null,
    rank_all_num_12      int(10)                             null,
    rank_all_num_24      int(10)                             null,
    rank_all_num_36      int(10)                             null,
    rank_all_num_60      int(10)                             null,
    fund_type            varchar(100)                        not null,
    update_time          timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid                 bigint                              not null,
    interval_return_0    decimal(18, 6)                      null,
    rank_0               int(10)                             null,
    rank_all_num_0       int(10)                             null,
    interval_return_0p25 decimal(18, 6)                      null,
    rank_0p25            int(10)                             null,
    rank_all_num_0p25    int(10)                             null,
    interval_return_all  decimal(18, 6)                      null,
    constraint InnerCode
        unique (InnerCode, SecuCode, EndDate),
    constraint jsid
        unique (jsid)
);

create index InnerCode_2
    on zhijunfund.mf_interval_return_1 (InnerCode);

create index SecuCode_2
    on zhijunfund.mf_interval_return_1 (SecuCode);
