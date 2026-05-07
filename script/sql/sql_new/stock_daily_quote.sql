CREATE TABLE zhijunfund.stock_daily_quote (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    code                    varchar(10)        NOT NULL         comment '股票代码',
    date                    datetime           NOT NULL         comment '日期',
    open                    decimal(10, 4)     NULL             comment '开盘价',
    close                   decimal(10, 4)     NULL             comment '收盘价',
    high                    decimal(10, 4)     NULL             comment '最高价',
    low                     decimal(10, 4)     NULL             comment '最低价',
    turnover_volume         decimal(19, 4)     NULL             comment '成交量(手)',
    turnover_value          decimal(19, 4)     NULL             comment '成交额(万元)',
    turnover_rate           decimal(19, 4)     NULL             comment '换手率',
    simple_return           decimal(16, 8)     NULL             comment '收益率',
    log_return              decimal(16, 8)     NULL             comment '对数收益率',
    change_range            decimal(16, 8)     NULL             comment '振幅',
    growth                  decimal(16, 8)     NULL             comment '涨跌',
    ma5                     decimal(16, 8)     NULL             comment '5日平均',
    ma10                    decimal(16, 8)     NULL             comment '10日平均',
    ma20                    decimal(16, 8)     NULL             comment '20日平均',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  date_code(date, code),
    KEY code_index (code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('stock_daily_quote', 1, 1, 1000, 0, now(), NULL);
