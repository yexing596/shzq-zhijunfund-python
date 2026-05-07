ALTER TABLE    fund_information ADD        IssueState      int(4)     null;
ALTER TABLE    fund_information  ADD        is_new          int(4)     null;


CREATE TABLE zhijunfund.fund_style_squared_up_all_stock (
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


CREATE TABLE zhijunfund.fund_rating_topsis_2 (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode                   int(11)            NOT NULL,
    SecuCode                    varchar(10)        NOT NULL,
    company                     varchar(100)       NOT NULL,
    month_date                  datetime           NOT NULL,
    topsis                      decimal(8, 6)      NOT NULL,
    stars                       tinyint(4)         NOT NULL,
    size                        decimal(19, 4)     ,
    fund_type                   text               NOT NULL,
    indicators_use              text               NOT NULL,
    period                      tinyint(4)         NOT NULL,
    IfQuarterEnd                tinyint(1)         NOT NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (InnerCode, SecuCode, month_date, period),
    UNIQUE KEY JSID (jsid),
    KEY        (SecuCode, month_date),
    KEY        (InnerCode, month_date),
    KEY        (month_date),
    KEY        (InnerCode),
    KEY        (SecuCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO fund_rating_topsis_2 SELECT * FROM fund_rating_topsis