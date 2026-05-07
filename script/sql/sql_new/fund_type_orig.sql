create table zhijunfund.fund_type_orig
(
    id                bigint auto_increment comment 'ID'
        primary key,
    innercode         int                                 not null comment '基金内部编码',
    secucode          varchar(30)                         not null comment '基金交易代码',
    maincode          varchar(30)                         not null comment '基金主代码',
    listed_state      tinyint                             null comment '上市状态',
    first_class_code  int                                 null comment '基金一级分类代码',
    second_class_code int                                 null comment '基金二级分类代码',
    third_class_code  int                                 null comment '基金三级分类代码',
    first_class_type  varchar(100)                        null comment '基金一级分类',
    second_class_type varchar(100)                        null comment '基金二级分类',
    third_class_type  varchar(100)                        null comment '基金三级分类',
    if_executed       int                                 null comment '是否有效',
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint JSID
        unique (jsid)
);

create index innercode
    on zhijunfund.fund_type_orig (innercode);

create index secucode
    on zhijunfund.fund_type_orig (secucode);
