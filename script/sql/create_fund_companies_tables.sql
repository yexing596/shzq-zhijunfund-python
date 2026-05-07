CREATE TABLE zhijunfund.fund_company_size (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    first_class_type        varchar(40)        NOT NULL,
    NV                      decimal(18, 9)     NULL             comment '规模(亿元)',
    rank_num                int(11)            NULL             comment '排名分子',
    all_num                 int(11)            NULL             comment '排名分母',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_EndDate_Type (InvestAdvisorCode, EndDate, first_class_type),
    KEY InvestAdvisorCode_EndDate (InvestAdvisorCode, EndDate),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_number_by_company (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    first_class_type        varchar(40)        NOT NULL,
    fund_number             int(11)            NULL             comment '基金数量',
    rank_num                int(11)            NULL             comment '排名分子',
    all_num                 int(11)            NULL             comment '排名分母',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_EndDate_Type (InvestAdvisorCode, EndDate, first_class_type),
    KEY InvestAdvisorCode_EndDate (InvestAdvisorCode, EndDate),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_manager_number (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    first_class_type        varchar(40)        NOT NULL,
    manager_number          int(11)            NULL             comment '经理数量',
    rank_num                int(11)            NULL             comment '排名分子',
    all_num                 int(11)            NULL             comment '排名分母',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_EndDate_Type (InvestAdvisorCode, EndDate, first_class_type),
    KEY InvestAdvisorCode_EndDate (InvestAdvisorCode, EndDate),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_manager_types (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    PersonalCode            bigint(20)         NOT NULL,
    Name                    varchar(30)        NOT NULL         comment '基金经理姓名',
    manager_type            varchar(40)        NOT NULL         comment '基金经理类型',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY PersonalCode_Type (PersonalCode, manager_type),
    KEY Type (manager_type),
    KEY PersonalCode (PersonalCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


CREATE TABLE zhijunfund.fund_number_by_year_and_company (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InvestAdvisorCode       int(11)            NOT NULL,
    EndDate                 datetime           NOT NULL         comment '交易日',
    first_class_type        varchar(40)        NOT NULL,
    fund_number             int(11)            NULL             comment '基金数量',
    rank_num                int(11)            NULL             comment '排名分子',
    all_num                 int(11)            NULL             comment '排名分母',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY Company_EndDate_Type (InvestAdvisorCode, EndDate, first_class_type),
    KEY InvestAdvisorCode_EndDate (InvestAdvisorCode, EndDate),
    KEY InvestAdvisorCode (InvestAdvisorCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


