create table zhijunfund.fund_labels_quick_select
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   int                                 not null,
    SecuCode    varchar(10)                         not null,
    EndDate     datetime                            not null,
    label       varchar(100)                        not null,
    type        varchar(10)                         not null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, SecuCode, EndDate, label),
    constraint jsid
        unique (jsid)
);
