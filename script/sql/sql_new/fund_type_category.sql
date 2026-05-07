create table zhijunfund.fund_type_category
(
    id                bigint auto_increment comment 'ID'
        primary key,
    first_class_code  int                                 null comment '基金一级分类代码',
    second_class_code int                                 null comment '基金二级分类代码',
    third_class_code  int                                 null comment '基金三级分类代码',
    first_class_type  varchar(100)                        null comment '基金一级分类',
    second_class_type varchar(100)                        null comment '基金二级分类',
    third_class_type  varchar(100)                        null comment '基金三级分类',
    update_time       timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid              bigint                              not null,
    constraint JSID
        unique (jsid)
);
