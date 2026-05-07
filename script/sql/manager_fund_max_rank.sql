CREATE TABLE manager_fund_max_rank (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NULL             comment '交易代码',
    end_date                datetime           NOT NULL         comment '交易日',
    rank                    int(10)            NULL             comment '排名分子',
    rank_all                int(10)            NULL             comment '排名分母',
    manager_max_return      decimal(8, 6)      NULL             comment '在任基金经理最长任职期间收益排名',
    update_time             timestamp           NOT NULL         comment '插入时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  stock_industrys (secucode, end_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('manager_fund_max_rank', 1, 1, 1000, 0, now(), NULL);