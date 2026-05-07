CREATE TABLE zhijunfund.mf_interval_return_latest (
    id                                    bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                              varchar(30)        NOT NULL         comment '基金交易代码',
    end_date                              datetime           NOT NULL         comment '日期',
    interval_return_week                  decimal(18, 6)     NULL             comment '近1周区间收益率',
    interval_return_1                     decimal(18, 6)     NULL             comment '近1月区间收益率',
    interval_return_3                     decimal(18, 6)     NULL             comment '近3月区间收益率',
    interval_return_6                     decimal(18, 6)     NULL             comment '近6月区间收益率',
    interval_return_thisyear              decimal(18, 6)     NULL             comment '今年以来区间收益率',
    interval_return_12                    decimal(18, 6)     NULL             comment '近1年区间收益率',
    interval_return_24                    decimal(18, 6)     NULL             comment '近2年区间收益率',
    interval_return_36                    decimal(18, 6)     NULL             comment '近3年区间收益率',
    interval_return_60                    decimal(18, 6)     NULL             comment '近5年区间收益率',
    interval_return_84                    decimal(18, 6)     NULL             comment '近7年区间收益率',
    interval_return_120                   decimal(18, 6)     NULL             comment '近10年区间收益率',
    interval_return_all                   decimal(18, 6)     NULL             comment '成立以来区间收益率',
    fund_type                             varchar(100)       NULL             comment '基金一级分类',
    update_time                           timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                                  bigint(20)         NOT NULL,
    UNIQUE KEY (secucode, end_date),
    UNIQUE KEY jsid (jsid),
    KEY        (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_interval_return_latest', 1, 1, 1000, 0, now(), NULL);
