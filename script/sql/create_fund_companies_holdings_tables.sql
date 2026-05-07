CREATE TABLE zhijunfund.fund_company_industry_ratio (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    Industry                varchar(40)        NOT NULL,
    ratio                   decimal(10, 6)     NOT NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_EndDate_Industry (InvestAdvisorCode, EndDate, Industry),
    KEY InvestAdvisorCode_EndDate (InvestAdvisorCode, EndDate),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_company_bond_type_ratio (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    BondType                varchar(40)        NOT NULL,
    ratio                   decimal(10, 6)     NOT NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_EndDate_Industry (InvestAdvisorCode, EndDate, BondType),
    KEY InvestAdvisorCode_EndDate (InvestAdvisorCode, EndDate),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_company_theme_ratio (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    theme_label             varchar(40)        NULL,
    ratio                   decimal(10, 6)     NULL,
    fund_number             int(11)            NULL,
    stars_3                 decimal(10, 6)     NULL,
    stars_5                 decimal(10, 6)     NULL,
    interval_return_12      decimal(10, 6)     NULL,
    ir_12_rank              decimal(10, 6)     NULL,
    sharpe_12               decimal(10, 6)     NULL,
    s_12_rank               decimal(10, 6)     NULL,
    interval_return_36      decimal(10, 6)     NULL,
    ir_36_rank              decimal(10, 6)     NULL,
    sharpe_36               decimal(10, 6)     NULL,
    s_36_rank               decimal(10, 6)     NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_Theme (InvestAdvisorCode, theme_label),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_company_industry_label (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    industry_label             varchar(40)        NULL,
    fund_number             int(11)            NULL,
    stars_3                 decimal(10, 6)     NULL,
    stars_5                 decimal(10, 6)     NULL,
    interval_return_12      decimal(10, 6)     NULL,
    ir_12_rank              decimal(10, 6)     NULL,
    sharpe_12               decimal(10, 6)     NULL,
    s_12_rank               decimal(10, 6)     NULL,
    interval_return_36      decimal(10, 6)     NULL,
    ir_36_rank              decimal(10, 6)     NULL,
    sharpe_36               decimal(10, 6)     NULL,
    s_36_rank               decimal(10, 6)     NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_Theme (InvestAdvisorCode, industry_label),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_company_style_ratio (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    style_label             varchar(40)        NULL,
    ratio                   decimal(10, 6)     NULL,
    fund_number             int(11)            NULL,
    stars_3                 decimal(10, 6)     NULL,
    stars_5                 decimal(10, 6)     NULL,
    interval_return_12      decimal(10, 6)     NULL,
    ir_12_rank              decimal(10, 6)     NULL,
    sharpe_12               decimal(10, 6)     NULL,
    s_12_rank               decimal(10, 6)     NULL,
    interval_return_36      decimal(10, 6)     NULL,
    ir_36_rank              decimal(10, 6)     NULL,
    sharpe_36               decimal(10, 6)     NULL,
    s_36_rank               decimal(10, 6)     NULL,
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_Theme (InvestAdvisorCode, style_label),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;