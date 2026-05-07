CREATE TABLE zhijunfund.manager_missingrate (
id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
manager_name            varchar(100)       NOT NULL         comment '基金经理名称',
end_date                datetime           NOT NULL         comment '日期',
period_1                decimal(18, 6)     NULL             comment '近1月缺失率',
period_3                decimal(18, 6)     NULL             comment '近3月缺失率',
period_6                decimal(18, 6)     NULL             comment '近6月缺失率',
period_12               decimal(18, 6)     NULL             comment '近1年缺失率',
period_24               decimal(18, 6)     NULL             comment '近2年缺失率',
period_36               decimal(18, 6)     NULL             comment '近3年缺失率',
period_60               decimal(18, 6)     NULL             comment '近5年缺失率',
period_84               decimal(18, 6)     NULL             comment '近7年缺失率',
period_120              decimal(18, 6)     NULL             comment '近10年缺失率',
period_week             decimal(18, 6)     NULL             comment '近1周缺失率',
period_thisyear         decimal(18, 6)     NULL             comment '今年以来缺失率',
period_all              decimal(18, 6)     NULL             comment '成立以来缺失率'
manager_type            int(11)            NOT NULL         comment '基金经理类型',
update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
jsid                    bigint(20)         NOT NULL,
UNIQUE KEY  JSID (jsid),
UNIQUE KEY Manager_Date_Type (manager_code, end_date, manager_type),
PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('manager_missingrate', 1, 1, 1000, 0, now(), NULL);
