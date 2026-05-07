CREATE TABLE zhijunfund.fund_hist_type (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    innercode                   int(11)            NOT NULL         comment '基金内部编码',
    secucode                    varchar(30)        NOT NULL         comment '基金交易代码',
    maincode                    varchar(30)        NOT NULL         comment '基金主代码',
    start_date                  datetime           NULL             comment '分类开始日期',
    first_class_code            int(11)            NULL             comment '基金一级分类代码',
    second_class_code           int(11)            NULL             comment '基金二级分类代码',
    third_class_code            int(11)            NULL             comment '基金三级分类代码',
    first_class_type            varchar(100)       NULL             comment '基金一级分类',
    second_class_type           varchar(100)       NULL             comment '基金二级分类',
    third_class_type            varchar(100)       NULL             comment '基金三级分类',
    if_executed                 int(11)            NULL             comment '是否有效',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY JSID (jsid),
    KEY        (secucode),
    KEY        (first_class_code),
    KEY        (second_class_code),
    KEY        (third_class_code),
    KEY        (first_class_type),
    KEY        (second_class_type),
    KEY        (third_class_type),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('fund_hist_type', 1, 1, 1000, 0, now(), NULL);
