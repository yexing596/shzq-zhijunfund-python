CREATE TABLE zhijunfund.fund_mean_return_by_label (
    id                bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    end_date          datetime           NULL             comment '日期',
    label             varchar(100)       NULL             comment '标签',
    mean_return    decimal(18, 6)     NULL             comment '收益率均值',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY JSID (jsid),
    UNIQUE KEY Label_Date (end_date, label),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('fund_mean_return_by_label', 1, 1, 1000, 0, now(), NULL);



