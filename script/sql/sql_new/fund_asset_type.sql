create table zhijunfund.fund_asset_type
(
    id                bigint auto_increment comment 'ID'
        primary key,
    secucode          varchar(30)                         not null comment '基金交易代码',
    maincode          varchar(30)                         not null comment '基金主代码',
    name_abbr         varchar(100)                        not null comment '基金简称',
    start_date        datetime                            null comment '成立日期',
    listed_state      tinyint                             null comment '上市状态',
    first_class_type  varchar(100)                        null comment '基金一级分类',
    second_class_type varchar(100)                        null comment '基金二级分类',
    third_class_type  varchar(100)                        null comment '基金三级分类',
    asset_type        varchar(100)                        null comment '基金资产配置分类',
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint JSID
        unique (jsid),
    constraint code_asset_type
        unique (secucode, asset_type),
    constraint secucode_2
        unique (secucode)
);
