CREATE TABLE zhijunfund.mf_accuunit_return (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    innercode               int(11)            NOT NULL         comment '基金内部编码',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    end_date                datetime           NOT NULL         comment '交易日',
    accuunitnv              decimal(18, 6)     NULL             comment '累计单位净值',
    accuunitnv_log_return   decimal(18, 6)     NULL             comment '累计净值对数日收益率',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (secucode, end_date),
    KEY         InnerCode_EndDate (innercode, end_date),
    KEY         SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_accuunit_return', 1, 1, 1000, 0, now(), NULL);
