CREATE TABLE zhijunfund.fund_manager_index (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
    manager_name            varchar(100)       NOT NULL         comment '基金经理名称',
    end_date                datetime           NOT NULL         comment '交易日',
    manager_return          decimal(8, 6)      NULL             comment '经理指数日收益率',
    size                    decimal(19, 4)     NULL             comment '管理规模',
    fund_codes              longtext           NULL             comment '计算当日指数所用到的基金代码',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Manager_EndDate (manager_code, end_date),
    KEY         Manager_Index (manager_code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('fund_manager_index', 1, 1, 1000, 0, now(), NULL)
