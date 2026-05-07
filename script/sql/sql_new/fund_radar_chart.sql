create table zhijunfund.fund_radar_chart
(
    id               bigint auto_increment comment 'id'
        primary key,
    InnerCode        bigint                              not null,
    delta_percentile decimal(8, 6)                       not null,
    update_time      timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid             bigint                              not null,
    constraint InnerCode
        unique (InnerCode),
    constraint jsid
        unique (jsid)
);
