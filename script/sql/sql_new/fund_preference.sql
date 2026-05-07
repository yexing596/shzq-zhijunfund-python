create table zhijunfund.fund_preference
(
    id              bigint auto_increment comment 'ID'
        primary key,
    secucode        varchar(30)                         not null comment '基金交易代码',
    report_date     datetime                            not null comment '报告期',
    preference      varchar(100)                        null comment '偏好名称',
    preference_type varchar(100)                        null comment '偏好类型',
    concentration   varchar(100)                        null comment '集中度',
    freq            tinyint(3)                          null comment '更新频率',
    update_time     timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid            bigint                              not null,
    constraint Code_Date_Pref
        unique (secucode, report_date, preference, freq),
    constraint JSID
        unique (jsid)
);

create index Code_Date
    on zhijunfund.fund_preference (secucode, report_date, preference_type, freq);

create index Code_Index
    on zhijunfund.fund_preference (secucode, preference_type, freq);
