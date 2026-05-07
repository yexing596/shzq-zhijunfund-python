create table zhijunfund.presave_asset_allocation_stability_rank
(
    id                bigint auto_increment comment 'id'
        primary key,
    innercode         int                                 not null,
    secucode          varchar(10)                         not null,
    first_class_type  varchar(100)                        not null,
    second_class_type varchar(100)                        null,
    end_date          datetime                            not null,
    unstability       decimal(10, 6)                      null,
    rank1             int(10)                             null,
    rank1_all_num     int(10)                             null,
    rank2             int(10)                             null,
    rank2_all_num     int(10)                             null,
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint innercode
        unique (innercode, secucode, end_date)
);
