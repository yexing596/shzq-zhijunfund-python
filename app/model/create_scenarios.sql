# 情景分析
CREATE TABLE zhijunfund.Scenarios_Record (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    Scenario                varchar(255)       NOT NULL,
    Start_Date              datetime           NOT NULL         comment '开始日期',
    End_Date              datetime           NOT NULL         comment '结束日期',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SD (Start_Date),
    KEY         S (Scenario),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


# 实时估值
CREATE TABLE zhijunfund.holding_tracking_data2 (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode               int(11)            NOT NULL,
    TradingDay              datetime           NOT NULL         comment '交易日',
    real_return             decimal(18, 10)    NULL             comment '实际日收益率',
    tracking_return         decimal(18, 10)    NULL             comment '持仓跟踪日收益率',
    index_return            decimal(18, 10)    NULL             comment '指数日收益率',
    r2_1                    decimal(18, 10)    NULL             comment '模型1的r2',
    alpha_1                 decimal(18, 10)    NULL             comment '模型1的alpha',
    beta_1                  decimal(18, 10)    NULL             comment '模型1的beta',
    M1                      decimal(18, 10)    NULL             comment '方法1的跟踪误差',
    M2                      decimal(18, 10)    NULL             comment '方法2的跟踪误差',
    M3                      decimal(18, 10)    NULL             comment '方法3的跟踪误差',
    r2_2                    decimal(18, 10)    NULL             comment '模型2的r2',
    alpha_2                 decimal(18, 10)    NULL             comment '模型2的alpha',
    beta1_2                  decimal(18, 10)    NULL             comment '模型2的beta1',
    beta2_2                  decimal(18, 10)    NULL             comment '模型2的beta2',
    M4                      decimal(18, 10)    NULL             comment '方法4的跟踪误差',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  InnerCode_TradingDay (InnerCode, TradingDay),
    KEY         InnerCode_Index (InnerCode),
    KEY         TradingDay_Index (TradingDay),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

CREATE TABLE zhijunfund.holding_tracking_data (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode               int(11)            NOT NULL,
    TradingDay              datetime           NOT NULL         comment '交易日',
    InfoPublDate            datetime           NOT NULL         comment '最近一个持仓公布日期',
    ComplexNV               decimal(18, 10)    NULL             comment '复权净值',
    real_return             decimal(18, 10)    NULL             comment '实际日收益率',
    tracking_return         decimal(18, 10)    NULL             comment '持仓跟踪日收益率',
    Publ_start_nv           decimal(18, 10)    NULL             comment '最近一个持仓公布日的净值',
    Publ_cum_return         decimal(18, 10)    NULL             comment '自最近一个持仓公布日后的累计跟踪收益',
    Publ_cum_nv             decimal(18, 10)    NULL             comment '持仓跟踪净值',
    tracking_error_nv       decimal(18, 10)    NULL             comment '净值跟踪误差',
    tracking_ratio_nv       decimal(18, 10)    NULL             comment '净值跟踪误差比',
    tracking_error_return   decimal(18, 10)    NULL             comment '日收益率跟踪误差',
    tracking_ratio_return   decimal(18, 10)    NULL             comment '日收益率跟踪误差比',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  InnerCode_TradingDay (InnerCode, TradingDay),
    UNIQUE KEY  code_PublDate_Day (InnerCode, InfoPublDate, TradingDay),
    KEY         InnerCode_Index (InnerCode),
    KEY         TradingDay_Index (TradingDay),
    KEY         InfoPublDate_Index (InfoPublDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


# 净值记录
CREATE TABLE zhijunfund.mutual_fund_ret_new (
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
    first_class_type        varchar(10)        NOT NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  SecuCode_EndDate (SecuCode, EndDate),
    KEY         InnerCode_EndDate (InnerCode, EndDate),
    KEY         InnerCode_Index (InnerCode),
    KEY         EndDate_Index (EndDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;



