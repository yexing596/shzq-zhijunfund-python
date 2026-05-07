create table zhijunfund.mf_rolling_return
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   int                                 not null,
    SecuCode    varchar(10)                         not null,
    EndDate     datetime                            not null,
    calendar    varchar(10)                         not null,
    Freq        int(5)                              not null,
    freq_return decimal(8, 6)                       null,
    freq_rank   int                                 null,
    fund_type   varchar(100)                        not null,
    all_num     int                                 null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, EndDate, Freq),
    constraint InnerCode_2
        unique (InnerCode, calendar, Freq),
    constraint JSID
        unique (jsid)
);

create index InnerCode_3
    on zhijunfund.mf_rolling_return (InnerCode);

create index InnerCode_5
    on zhijunfund.mf_rolling_return (InnerCode, EndDate);

create index SecuCode
    on zhijunfund.mf_rolling_return (SecuCode);
