CREATE TABLE zhijunfund.fund_label_category (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    first_label_type            varchar(100)       NULL             comment '基金一级标签',
    label                       varchar(100)       NULL             comment '基金标签',
    priority                    int(4)             NULL             comment '优先级',
    first_row                   int(2)             NULL             comment '是否显示在第一行',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY JSID (jsid),
    KEY        (first_label_type),
    KEY        (label),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
