CREATE TABLE zhijunfund.mf_indicator_mean (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    fund_type                   varchar(100)       NULL             comment '基金三级分类',
    end_date                    datetime           NOT NULL         comment '日期',
    interval_return             decimal(18, 6)     NULL             comment '区间收益率',
    annual_return               decimal(18, 6)     NULL             comment '年化收益率',
    ex_annual_return            decimal(18, 6)     NULL             comment '超额年化收益率',
    maximum_drawdown            decimal(18, 6)     NULL             comment '最大回撤',
    maximum_return              decimal(18, 6)     NULL             comment '最大收益',
    sharpe                      decimal(18, 6)     NULL             comment '夏普比率',
    volatility                  decimal(18, 6)     NULL             comment '年化波动率',
    period                      varchar(30)        NULL             comment '时间区间',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Fundtype_Date_Period (fund_type, end_date, period),
    KEY         Fundtype_Date_Index (fund_type, end_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;



INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_indicator_mean', 1, 1, 1000, 0, now(), NULL);
