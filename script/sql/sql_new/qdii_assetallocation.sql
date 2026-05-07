CREATE TABLE zhijunfund.qdii_assetallocation (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    info_date               datetime           NULL             comment '信息发布日期',
    report_date             datetime           NOT NULL         comment '报告期',
    asset_type_code         int(11)            NULL             comment '资产种类代码',
    asset_type              varchar(100)       NULL             comment '资产种类',
    market_value            decimal(19, 4)     NULL             comment '资产市值(元)',
    ratio_asset             decimal(18, 6)     NULL             comment '占资产总值比例',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Asset (secucode, report_date, asset_type_code),
    KEY         SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
