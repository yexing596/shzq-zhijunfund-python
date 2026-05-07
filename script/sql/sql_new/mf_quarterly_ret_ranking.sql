CREATE TABLE zhijunfund.mf_quarterly_ret_ranking (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    secucode                    varchar(30)        NOT NULL         comment '基金交易代码',
    year                        int(4)             NULL             comment '年',
    quarter                     int(2)             NULL             comment '季',
    rank_num                    int(10)            NULL             comment '收益率排名分子',
    rank_all_num                int(10)            NULL             comment '收益率排名分母',
    fund_type                   varchar(100)       NULL             comment '基金一级分类',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_Quarter (secucode, year, quarter),
    KEY         SecuCode_Index (secucode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_quarterly_ret_ranking', 1, 1, 1000, 0, now(), NULL);
