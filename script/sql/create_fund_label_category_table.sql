CREATE TABLE zhijunfund.fund_label_category (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    first_class_type            text               NOT NULL,
    second_class_type           text               NOT NULL,
    third_class_type            text               NOT NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
