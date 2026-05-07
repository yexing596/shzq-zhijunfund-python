CREATE TABLE funddata.fund_stockdetail (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    info_date               datetime           NULL             comment '信息发布日期',
    report_date             datetime           NOT NULL         comment '报告期',
    stock_code              varchar(30)        NULL             comment '股票代码',
    stock_abbr              varchar(100)       NULL             comment '股票简称',
    shares                  decimal(18, 4)     NULL             comment '持股数量(股)',
    shares_change           decimal(18)        NULL             comment '较上期持仓量变动',
    changes                 varchar(30)        NULL             comment '较上期变化',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    industry                varchar(100)       NULL             comment '行业',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Stock (secucode, report_date, stock_code),
    KEY         SecuCode_Index (secucode),

    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
