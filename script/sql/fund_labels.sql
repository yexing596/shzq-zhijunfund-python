CREATE TABLE zhijunfund.fund_labels (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    InnerCode                   int(11)            NOT NULL         comment '基金内部代码',
    SecuCode                    varchar(30)        NOT NULL         comment '基金交易代码',
    EndDate                     datetime           NOT NULL         comment '日期',
    label                       varchar(100)       NOT NULL         comment '基金标签',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Label (InnerCode, SecuCode, EndDate, label),
    KEY   (InnerCode),
    KEY (SecuCode),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
