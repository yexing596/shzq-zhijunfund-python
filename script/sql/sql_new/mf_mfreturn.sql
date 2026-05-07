CREATE TABLE zhijunfund.mf_mfreturn (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    innercode               int(11)            NOT NULL         comment '基金内部编码',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    end_date                datetime           NOT NULL         comment '交易日',
    complexnv               decimal(18, 6)     NULL             comment '复权单位净值',
    complex_log_return      decimal(18, 6)     NULL             comment '复权净值对数日收益率',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    KEY SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
