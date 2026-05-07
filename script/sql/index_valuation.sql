CREATE TABLE zhijunfund.index_valuation (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    index_code              varchar(30)        NOT NULL         comment '指数代码',
    tradingday              datetime           NOT NULL         comment '交易日',
    totalmv                 decimal(19, 4)     NULL             comment '总市值',
    negotiablemv            decimal(19, 4)     NULL             comment '流通总市值',
    pe                      decimal(19, 4)     NULL             comment '滚动市盈率',
    pe_lyr                  decimal(19, 4)     NULL             comment '静态市盈率(LYR)',
    pb                      decimal(19, 4)     NULL             comment '市净率(LF)',
    pb_mrq                  decimal(19, 4)     NULL             comment '市净率(MRQ)',
    ps                      decimal(19, 4)     NULL             comment '静态市销率',
    ps_ttm                   decimal(19, 4)     NULL             comment '滚动市销率',
    peg                     decimal(19, 4)     NULL             comment '历史PEG',
    pcf_lyr                 decimal(19, 4)     NULL             comment '静态市现率(LYR)',
    pcf_ttm                 decimal(19, 4)     NULL             comment '滚动市现率',
    dividendratio           decimal(19, 4)      NULL             comment '滚动股息率(%)',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  IndexCode_EndDate (index_code, tradingday),
    KEY         IndexCode_Index (index_code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('index_valuation', 1, 1, 1000, 0, now(), NULL)
