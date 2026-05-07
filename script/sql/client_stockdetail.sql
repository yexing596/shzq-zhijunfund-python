CREATE TABLE zhijunfund.client_stockdetail (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    user_id                 bigint(30)         NOT NULL         comment 'user id',
    client_id               bigint(30)         NOT NULL         comment 'client id',
    report_date             datetime           NOT NULL         comment '报告期',
    stock_innercode         int(11)            NULL             comment '股票内部编码',
    stock_code              varchar(30)        NULL             comment '股票代码',
    stock_abbr              varchar(100)       NULL             comment '股票简称',
    changes                 varchar(30)        NULL             comment '较上期变化',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    industry                varchar(100)       NULL             comment '行业',
    fund_number             int(11)            NULL             comment '持有基金个数',
    total_number            int(11)            NULL             comment '基金总数',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Client_Date_Stock (user_id, client_id, report_date, stock_code),
    KEY         Client_Index (user_id, client_id),
    KEY         Client_Date (client_id, report_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('client_stockdetail', 1, 1, 1000, 0, now(), NULL);
