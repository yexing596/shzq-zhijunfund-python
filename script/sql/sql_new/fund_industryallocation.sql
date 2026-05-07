CREATE TABLE zhijunfund.fund_industryallocation (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    report_date             datetime           NOT NULL         comment '报告期',
    standard                int(11)            NULL             comment '行业分类标准',
    industry                varchar(100)       NULL             comment '行业名称',
    market_value            decimal(19, 4)     NULL             comment '资产市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    port_type               tinyint(3)         NULL             comment '资产类型',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Standard_Ind_Port (secucode, report_date, standard, industry, port_type),
    KEY         Code_Date_Standard_Port (secucode, report_date, standard, port_type),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
