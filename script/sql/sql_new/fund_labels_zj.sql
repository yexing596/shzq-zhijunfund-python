create table zhijunfund.fund_labels_zj
(
    id          bigint auto_increment comment 'id'
        primary key,
    InnerCode   int(10)                             not null,
    SecuCode    varchar(10)                         not null,
    EndDate     datetime                            not null,
    label       varchar(100)                        not null,
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint InnerCode
        unique (InnerCode, SecuCode, EndDate, label),
    constraint jsid
        unique (jsid)
);

create index InnerCode_2
    on zhijunfund.fund_labels_zj (InnerCode);

create index SecuCode
    on zhijunfund.fund_labels_zj (SecuCode);
