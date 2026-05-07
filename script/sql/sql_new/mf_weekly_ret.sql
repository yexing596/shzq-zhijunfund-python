CREATE TABLE zhijunfund.mf_weekly_ret (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    secucode                    varchar(30)        NOT NULL         comment '基金交易代码',
    end_date                    datetime           NOT NULL         comment '交易日',
    year                        int(4)             NULL             comment '年',
    week                        int(2)             NULL             comment '周',
    weekly_return               decimal(18, 6)     NULL             comment '复权净值周收益率',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (secucode, end_date),
    UNIQUE KEY  SecuCode_Week (secucode, year, week),
    KEY         SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_weekly_ret', 1, 1, 1000, 0, now(), NULL);
