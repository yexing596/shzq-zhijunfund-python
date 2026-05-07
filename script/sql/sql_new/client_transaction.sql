create table zhijunfund.client_transaction
(
    id             bigint(30) auto_increment comment 'id'
        primary key,
    client_id      bigint(30)               not null comment '顾客id',
    secuCode       varchar(30)              not null comment '基金代码',
    innercode      int(20)                  not null comment '基金内部代码',
    tradingDay     datetime                 not null comment '交易日',
    costNV         decimal(18, 8)           null comment '成交净值',
    transaction    int(4)                   null comment '交易方向',
    amount         decimal(18, 2)           null comment '成交数量',
    status         varchar(255)             null comment '状态',
    create_time    timestamp                null comment '创建时间',
    create_user    int                      not null comment '创建的用户',
    update_time    timestamp                null comment '更新时间',
    update_user    int                      not null comment '更新人',
    jsid           bigint                   null,
    TransactionFee varchar(20) default '0%' not null
);

create index idx_chs_create_user_client_id_InnerCode_transaction
    on zhijunfund.client_transaction (create_user, client_id, innercode, status, transaction);
