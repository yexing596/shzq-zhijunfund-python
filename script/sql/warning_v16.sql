CREATE TABLE zhijunfund.stock_warning (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    code                        varchar(10)        NOT NULL,
    Start_Date                  datetime           NOT NULL,
    End_Date                    datetime           NOT NULL,
    event                       int(5)             NOT NULL,
    description                 varchar(200)       NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (code, Start_Date, event),
    UNIQUE KEY JSID (jsid),
    KEY          (code),
    KEY          (Start_Date),
    KEY          (End_Date),
    KEY          (event),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

CREATE TABLE zhijunfund.fund_warning (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    InnerCode                   int(10)            NOT NULL,
    Start_Date                  datetime           NOT NULL,
    End_Date                    datetime           NOT NULL,
    event                       int(5)             NOT NULL,
    description                 varchar(200)       NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (InnerCode, Start_Date, event),
    UNIQUE KEY JSID (jsid),
    KEY          (InnerCode),
    KEY          (Start_Date),
    KEY          (End_Date),
    KEY          (event),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;











