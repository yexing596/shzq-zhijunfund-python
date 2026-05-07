CREATE TABLE zhijunfund.mf_fundtradeinfo (
    id                      bigint(20)          NOT NULL         AUTO_INCREMENT  comment 'ID',
    maincode                varchar(30)        NULL             comment '基金主代码',
    report_date             datetime            NULL             comment '发布时间',
    buying_cost             decimal(19,4)       NULL             comment '买入股票成本',
    selling_income          decimal(19,4)       NULL             comment '卖出股票成本',
    turnover_rate           decimal(18,6)       NULL             comment '换手率(%)',
    update_time             timestamp           NOT NULL         comment '插入时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)          NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  miancode_date (maincode, report_date),
    KEY         (maincode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_fundtradeinfo', 1, 1, 1000, 0, now(), NULL);
