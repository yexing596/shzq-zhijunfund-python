CREATE TABLE zhijunfund.client_holding_by_quarter (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    user_id                     bigint(30)         NOT NULL         comment 'user id',
    client_id                   bigint(30)         NOT NULL         comment 'client id',
    secucode                    varchar(30)        NOT NULL         comment '基金交易代码',
    end_date                    datetime           NOT NULL         comment '日期',
    amount                      decimal(18, 2)     NULL             comment '持仓份额',
    unitnv                      decimal(18, 6)     NULL             comment '单位净值',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY JSID (jsid),
    UNIQUE KEY Client_Date (user_id, client_id, secucode, end_date),
    KEY      Client_Date  (client_id, end_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('client_holding_by_quarter', 1, 1, 1000, 0, now(), NULL);
