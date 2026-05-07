CREATE TABLE zhijunfund.mutual_fund_ret (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode               int(11)            NOT NULL,
    SecuCode                varchar(10)        NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    unitnv                  decimal(18, 6)     NULL             comment '单位净值',
    accuunitnv              decimal(18, 6)     NULL             comment '累计单位净值',
    complexnv               decimal(18, 6)     NULL             comment '复权单位净值',
    unitnv_log_return       decimal(18, 6)     NULL,
    accuunitnv_log_return   decimal(18, 6)     NULL,
    complex_log_return      decimal(18, 6)     NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (SecuCode, EndDate),
    KEY         InnerCode_EndDate (InnerCode, EndDate),
    KEY         InnerCode_Index (InnerCode),
    KEY         EndDate_Index (EndDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.mutual_fund_weekly_ret (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode                   int(11)            NOT NULL,
    SecuCode                    varchar(10)        NOT NULL,
    EndDate                     datetime           NOT NULL         comment '交易日',
    year                        int(4)             NULL,
    week                        int(2)             NULL,
    unitnv                      decimal(18, 6)     NULL             comment '单位净值',
    accuunitnv                  decimal(18, 6)     NULL             comment '累计单位净值',
    complexnv                   decimal(18, 6)     NULL             comment '复权单位净值',
    unitnv_weekly_return        decimal(18, 6)     NULL,
    accuunitnv_weekly_return    decimal(18, 6)     NULL,
    complex_weekly_return       decimal(18, 6)     NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (SecuCode, EndDate),
    UNIQUE KEY  SecuCode_Week (SecuCode, year, week),
    KEY         InnerCode_EndDate (InnerCode, EndDate),
    KEY         InnerCode_Index (InnerCode),
    KEY         EndDate_Index (EndDate),
    KEY         Year_Week_Index (year, week),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.mutual_fund_monthly_ret (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode                   int(11)            NOT NULL,
    SecuCode                    varchar(10)        NOT NULL,
    EndDate                     datetime           NOT NULL         comment '交易日',
    year                        int(4)             NULL,
    month                       int(2)             NULL,
    unitnv                      decimal(18, 6)     NULL             comment '单位净值',
    accuunitnv                  decimal(18, 6)     NULL             comment '累计单位净值',
    complexnv                   decimal(18, 6)     NULL             comment '复权单位净值',
    unitnv_monthly_return       decimal(18, 6)     NULL,
    accuunitnv_monthly_return   decimal(18, 6)     NULL,
    complex_monthly_return      decimal(18, 6)     NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (SecuCode, EndDate),
    UNIQUE KEY  SecuCode_Month (SecuCode, year, month),
    KEY         InnerCode_EndDate (InnerCode, EndDate),
    KEY         InnerCode_Index (InnerCode),
    KEY         EndDate_Index (EndDate),
    KEY         Year_Month_Index (year, month),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.zj_fund_scenarios (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    scenario_type               int(4)             NOT NULL         comment '事件类型',
    scenario_name               varchar(300)       NOT NULL         comment '事件名称',
    start_date                  datetime           NOT NULL         comment '起始日期',
    end_date                    datetime           NOT NULL         comment '结束日期',
    description                 varchar(300)       NULL             comment '事件描述',
    scenario_status             varchar(20)        NOT NULL         comment '事件状态',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    KEY         StartDate (start_date),
    KEY         EndDate (end_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
