create table zhijunfund.Scenarios_Record
(
    id          bigint auto_increment comment 'id'
        primary key,
    Scenario    varchar(255)                        not null,
    Start_Date  datetime                            not null comment '开始日期',
    End_Date    datetime                            not null comment '结束日期',
    update_time timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid        bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint SD
        unique (Start_Date)
);
