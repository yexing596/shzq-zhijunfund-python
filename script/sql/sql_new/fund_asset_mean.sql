create table zhijunfund.fund_asset_mean
(
    id            bigint auto_increment comment 'id'
        primary key,
    fund_type     varchar(100)                        not null,
    EndDate       datetime                            not null,
    AssetTypeCode int                                 null,
    Ratio         decimal(8, 6)                       null,
    update_time   timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid          bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint fund_type
        unique (fund_type, EndDate, AssetTypeCode)
);

create index EndDate
    on zhijunfund.fund_asset_mean (EndDate);
