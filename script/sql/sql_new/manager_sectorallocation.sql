CREATE TABLE zhijunfund.manager_sectorallocation (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
    manager_name            varchar(100)       NOT NULL         comment '基金经理名称',
    report_date             datetime           NOT NULL         comment '报告期',
    sector                  varchar(100)       NULL             comment '板块名称',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    ratio_change            decimal(18, 6)     NULL             comment '比例较上期变动',
    port_type               tinyint(3)         NULL             comment '资产类型',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Manager_Date_Sector_Port (manager_code, report_date, sector, port_type),
    KEY         Manager_Date_Port (manager_code, report_date, port_type),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
