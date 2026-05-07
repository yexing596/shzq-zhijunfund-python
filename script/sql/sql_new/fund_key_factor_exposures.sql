create table zhijunfund.fund_key_factor_exposures
(
    id               bigint auto_increment comment 'id'
        primary key,
    InnerCode        int                                 not null,
    SecuCode         varchar(10)                         not null,
    first_class_type varchar(100)                        not null,
    TradingDay       datetime                            not null comment '交易日',
    country          decimal(10, 6)                      not null,
    beta             decimal(10, 6)                      not null,
    momentum         decimal(10, 6)                      not null,
    size             decimal(10, 6)                      not null,
    earnings_yield   decimal(10, 6)                      not null,
    residual_vol     decimal(10, 6)                      not null,
    growth           decimal(10, 6)                      not null,
    book_to_price    decimal(10, 6)                      not null,
    leverage         decimal(10, 6)                      not null,
    liquidity        decimal(10, 6)                      not null,
    non_linear_size  decimal(10, 6)                      not null,
    ind_0            decimal(10, 6)                      not null,
    ind_1            decimal(10, 6)                      not null,
    ind_2            decimal(10, 6)                      not null,
    ind_3            decimal(10, 6)                      not null,
    ind_4            decimal(10, 6)                      not null,
    ind_5            decimal(10, 6)                      not null,
    ind_6            decimal(10, 6)                      not null,
    ind_7            decimal(10, 6)                      not null,
    ind_8            decimal(10, 6)                      not null,
    ind_9            decimal(10, 6)                      not null,
    ind_10           decimal(10, 6)                      not null,
    ind_11           decimal(10, 6)                      not null,
    ind_12           decimal(10, 6)                      not null,
    ind_13           decimal(10, 6)                      not null,
    ind_14           decimal(10, 6)                      not null,
    ind_15           decimal(10, 6)                      not null,
    ind_16           decimal(10, 6)                      not null,
    ind_17           decimal(10, 6)                      not null,
    ind_18           decimal(10, 6)                      not null,
    ind_19           decimal(10, 6)                      not null,
    ind_20           decimal(10, 6)                      not null,
    ind_21           decimal(10, 6)                      not null,
    ind_22           decimal(10, 6)                      not null,
    ind_23           decimal(10, 6)                      not null,
    ind_24           decimal(10, 6)                      not null,
    ind_25           decimal(10, 6)                      not null,
    ind_26           decimal(10, 6)                      not null,
    ind_27           decimal(10, 6)                      not null,
    residual         decimal(10, 6)                      not null,
    update_time      timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid             bigint                              not null,
    constraint Code_Date
        unique (SecuCode, TradingDay),
    constraint JSID
        unique (jsid)
);

create index Date_Index
    on zhijunfund.fund_key_factor_exposures (TradingDay);

create index InnerCode_EndDate
    on zhijunfund.fund_key_factor_exposures (InnerCode, TradingDay);

create index InnerCode_Index
    on zhijunfund.fund_key_factor_exposures (InnerCode);
