CREATE TABLE zhijunfund.mf_mfweeklyyield (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    end_date                datetime           NOT NULL         comment '交易日',
    daily_profit            decimal(18, 6)     NULL             comment '每万份基金单位当日收益(元)',
    latest_weeklyyield      decimal(18, 8)     NULL             comment '最近7日折算年收益率',
    involved_days           int(11)            NULL             comment '涉及天数',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (secucode, end_date),
    KEY         SecuCode_Index (secucode),
    KEY         EndDate_Index (end_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_mfweeklyyield', 1, 1, 1000, 0, now(), NULL);
