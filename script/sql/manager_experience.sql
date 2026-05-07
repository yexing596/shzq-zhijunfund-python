CREATE TABLE zhijunfund.manager_experience (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
    manager_name            varchar(100)       NOT NULL         comment '基金经理名称',
    company_code            int(11)            NULL             comment '基金管理人编号',
    begin_date              datetime           NULL             comment '开始日期',
    end_date                datetime           NULL             comment '截止日期',
    employment_company      decimal(18, 2)     NULL             comment '本公司管理年限(月)',
    employment_average      decimal(18, 2)     NULL             comment '历史平均管理年限(月)',
    employment_all          decimal(18, 2)     NULL             comment '总计管理年限(月)',
    incumbent               tinyint(3)         NULL             comment '是否在任',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Manager_Date (manager_code, begin_date),
    KEY         Manager_Index (manager_code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;



INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('manager_experience', 1, 1, 1000, 0, now(), NULL);
