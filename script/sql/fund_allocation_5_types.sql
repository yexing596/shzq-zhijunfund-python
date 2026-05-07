CREATE TABLE zhijunfund.fund_allocation_5_types (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                    varchar(30)        NOT NULL         comment '基金交易代码',
    maincode                    varchar(30)        NOT NULL         comment '基金主代码',
    end_date                    datetime           NOT NULL         comment '生成日期',
    use_default                 tinyint(4)         NOT NULL         comment '是否使用同类平均',
    stock_in_ta                 decimal(18,10)     NULL             comment '股票资产占总资产比',
    bond_in_ta                  decimal(18,10)     NULL             comment '纯债资产占总资产比',
    cashequiv_in_ta             decimal(18,10)     NULL             comment '货币类资产占总资产比',
    precmetal_in_ta             decimal(18,10)     NULL             comment '贵金属资产占总资产比',
    others_in_ta                decimal(18,10)     NULL             comment '其它资产占总资产比',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (secucode, maincode),
    UNIQUE KEY JSID (jsid),
    KEY        (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
