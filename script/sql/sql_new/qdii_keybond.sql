CREATE TABLE zhijunfund.qdii_keybond (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    info_date               datetime           NULL             comment '信息发布日期',
    report_date             datetime           NOT NULL         comment '报告期',
    bond_code               varchar(50)        NULL             comment '债券代码',
    bond_abbr               varchar(250)       NULL             comment '债券简称',
    volume                  decimal(18, 4)     NULL             comment '持有数量(张)',
    volume_change           decimal(18)        NULL             comment '较上期持仓量变动',
    changes                 varchar(30)        NULL             comment '较上期变化',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Bond (secucode, report_date, bond_code),
    KEY         SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
