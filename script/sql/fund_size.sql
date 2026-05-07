CREATE TABLE zhijunfund.fund_size(
id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
secucode                varchar(30)        NOT NULL         comment '基金交易代码',
report_date             datetime           NULL             comment '报告期',
size                    decimal(19, 4)     NULL             comment '基金规模',
update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
jsid                    bigint(20)         NOT NULL,
UNIQUE KEY (secucode, report_date),
UNIQUE KEY JSID (jsid),
KEY          (secucode),
KEY         Updatetime_Index (update_time),
PRIMARY KEY (id)
)ENGINE=InnoDB DEFAULT CHARSET=utf8;
