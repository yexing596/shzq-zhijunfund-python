CREATE TABLE zhijunfund.fund_style_squared_up (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode                   int(11)            NOT NULL,
    SecuCode                    varchar(10)        NOT NULL,
    MainCode                    varchar(10)        NOT NULL,
    EndDate                     datetime           NOT NULL,
    Style                       varchar(255)       NULL,
    Ratio                       decimal(8, 6)      NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (InnerCode, EndDate,Style),
    UNIQUE KEY JSID (jsid),
    KEY          (InnerCode),
    KEY          (SecuCode),
    KEY          (EndDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;



CREATE TABLE zhijunfund.fund_asset_mean (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    fund_type                   varchar(10)        NOT NULL,
    EndDate                     datetime           NOT NULL,
    AssetTypeCode               int                NULL,
    Ratio                       decimal(8, 6)      NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (fund_type,EndDate,AssetTypeCode),
    UNIQUE KEY JSID (jsid),
    KEY          (EndDate),
    KEY          (fund_type,EndDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_risk_indicators_mean (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    EndDate                     datetime           NOT NULL,
    fund_type                   varchar(10)        NOT NULL,
    alpha                       decimal(10, 6)     NULL,
    beta                        decimal(8, 6)      NULL,
    maximum_drawdown            decimal(8, 6)      NULL,
    volatility                  decimal(8, 6)      NULL,
    sharpe                      decimal(8, 6)      NULL,
    period                      varchar(10)        NOT NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (EndDate,fund_type,period),
    UNIQUE KEY JSID (jsid),
    KEY          (EndDate),
    KEY          (fund_type,EndDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;



CREATE TABLE zhijunfund.index_indicators (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    code                        varchar(10)        NOT NULL,
    EndDate                     datetime           NOT NULL,
    interval_return             decimal(8, 6)      NULL,
    annual_return               decimal(8, 6)      NULL,
    ex_annual_return            decimal(8, 6)      NULL,
    kurtosis                    decimal(8, 6)      NULL,
    ex_kurtosis                 decimal(8, 6)      NULL,
    skewness                    decimal(8, 6)      NULL,
    ex_skewness                 decimal(8, 6)      NULL,
    positive_ratio              decimal(8, 6)      NULL,
    ex_positive_ratio           decimal(8, 6)      NULL,
    volatility                  decimal(8, 6)      NULL,
    ex_volatility               decimal(8, 6)      NULL,
    maximum_drawdown            decimal(8, 6)      NULL,
    avg_drawdown                decimal(8, 6)      NULL,
    var                         decimal(8, 6)      NULL,
    down_std                    decimal(8, 6)      NULL,
    ex_down_std                 decimal(8, 6)      NULL,
    alpha                       decimal(10, 6)     NULL,
    beta                        decimal(8, 6)      NULL,
    sharpe                      decimal(8, 6)      NULL,
    sortino                     decimal(8, 6)      NULL,
    information_ratio           decimal(8, 6)      NULL,
    return_to_drawdown          decimal(8, 6)      NULL,
    treynor                     decimal(8, 6)      NULL,
    period                      varchar(10)        NOT NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (EndDate,code,period),
    UNIQUE KEY JSID (jsid),
    KEY         (EndDate),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

CREATE TABLE zhijunfund.fund_manager_jql (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    PersonalCode                int                NULL,
    Name                       varchar(10)         NULL,
    Company                    varchar(255)        NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (PersonalCode),
    UNIQUE KEY JSID (jsid),
    KEY          (PersonalCode),
    KEY          (Name),
    KEY          (Company),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
