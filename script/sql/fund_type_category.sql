CREATE TABLE zhijunfund.fund_type_category (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    first_class_code            int(11)            NULL             comment '基金一级分类代码',
    second_class_code           int(11)            NULL             comment '基金二级分类代码',
    third_class_code            int(11)            NULL             comment '基金三级分类代码',
    first_class_type            varchar(100)       NULL             comment '基金一级分类',
    second_class_type           varchar(100)       NULL             comment '基金二级分类',
    third_class_type            varchar(100)       NULL             comment '基金三级分类',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY JSID (jsid),
    KEY        (first_class_code),
    KEY        (second_class_code),
    KEY        (third_class_code),
    KEY        (first_class_type),
    KEY        (second_class_type),
    KEY        (third_class_type),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
