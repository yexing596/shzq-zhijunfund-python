CREATE TABLE zhijunfund.fund_hist_labels (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                    varchar(30)        NOT NULL         comment '基金交易代码',
    start_date                  datetime           NOT NULL         comment '开始日期',
    end_date                    datetime           NULL             comment '结束日期',
    label                       varchar(100)       NOT NULL         comment '基金标签',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Label (secucode, start_date, end_date, label),
    KEY (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('fund_hist_labels', 1, 1, 1000, 0, now(), NULL);
