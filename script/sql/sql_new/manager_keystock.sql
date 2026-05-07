CREATE TABLE zhijunfund.manager_keystock (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
    manager_name            varchar(100)       NOT NULL         comment '基金经理名称',
    report_date             datetime           NOT NULL         comment '报告期',
    stock_code              varchar(50)        NULL             comment '股票代码',
    stock_abbr              varchar(250)       NULL             comment '股票简称',
    shares                  decimal(18, 4)     NULL             comment '持股数量(股)',
    shares_change           decimal(18)        NULL             comment '较上期持仓量变动',
    changes                 varchar(30)        NULL             comment '较上期变化',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    fund_number             int(11)            NULL             comment '持有基金个数',
    total_number            int(11)            NULL             comment '基金总数',
    industry                varchar(100)       NULL             comment '行业',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Manager_Date_Stock (manager_code, report_date, stock_code),
    KEY         Manager_Index (manager_code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `funddata`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('manager_keystock', 1, 1, 1000, 0, now(), NULL);
