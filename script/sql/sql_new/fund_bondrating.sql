CREATE TABLE zhijunfund.fund_bondrating (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    info_date               datetime           NULL             comment '信息发布日期',
    report_date             datetime           NOT NULL         comment '报告期',
    rating_type             int(11)            NULL             comment '评级类别',
    bond_rating             varchar(50)        NULL             comment '债券信用等级',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Rating (secucode, report_date, rating_type, bond_rating),
    KEY         SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
