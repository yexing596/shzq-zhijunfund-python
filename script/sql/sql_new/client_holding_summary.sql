create table zhijunfund.client_holding_summary
(
    ID                bigint(30) auto_increment
        primary key,
    user_id           bigint(30)                          null,
    client_id         bigint(30)                          null comment '客户id',
    SecuCode          varchar(30)                         null comment '基金代码',
    InnerCode         int                                 null comment '基金内部代码',
    TradingDay        datetime                            null comment '交易日',
    EndDate           datetime                            null comment '最新净值日',
    UnitNV            decimal(18, 6)                      null comment '最新单位净值
',
    CostNV            decimal(18, 6)                      null comment '成交净值',
    amount            decimal(18, 2)                      null comment '持仓份额',
    holding_balance   decimal(19, 4)                      null comment '持仓金额(元)',
    holding_cost      decimal(19, 4)                      null comment '持仓成本(元)',
    holding_profit    decimal(19, 4)                      null comment '持有收益(元)
',
    holding_return    decimal(18, 6)                      null comment '持有收益率',
    holding_period    int(10)                             null comment '持有天数',
    growth_rate       decimal(18, 8)                      null comment '涨跌幅',
    last_day_return   decimal(19, 4)                      null comment '昨日收益',
    dividend_reinvest int(4)                              null comment '分红投资方式
',
    status            varchar(10)                         null comment '状态(active,inactive)',
    create_time       timestamp                           null comment '创建时间',
    update_time       timestamp default CURRENT_TIMESTAMP null on update CURRENT_TIMESTAMP comment '修改时间',
    create_id         bigint(30)                          null comment '创建人',
    update_id         bigint(30)                          null comment '修改人',
    jsid              bigint                              null
);

create index idx_chs_user_id_client_id_InnerCode
    on zhijunfund.client_holding_summary (user_id, client_id, InnerCode, status);

create index idx_chs_user_id_client_id_InnerCode_status
    on zhijunfund.client_holding_summary (user_id, client_id, status, InnerCode);
