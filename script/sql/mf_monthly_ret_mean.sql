CREATE TABLE zhijunfund.mf_monthly_ret_mean (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    year                        int(4)             NULL             comment '年',
    month                       int(2)             NULL             comment '月',
    mean_return                 decimal(18, 6)     NULL             comment '同类平均',
    fund_type                   varchar(100)       NULL             comment '基金三级分类',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Type_Month (fund_type, year, month),
    KEY         Year_Month_Index (year, month),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_monthly_ret_mean', 1, 1, 1000, 0, now(), NULL);
