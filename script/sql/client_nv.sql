CREATE TABLE zhijunfund.client_nv (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    user_id                     bigint(30)         NOT NULL         comment 'user id',
    client_id                   bigint(30)         NOT NULL         comment 'client id',
    end_date                    datetime           NOT NULL         comment '日期',
    daily_return                decimal(18, 6)     NULL             comment '日收益率',
    daily_profit                decimal(18, 6)     NULL             comment '日收益金额',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY JSID (jsid),
    UNIQUE KEY Client_Date (user_id, client_id, end_date),
    KEY      Client_ID  (client_id),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('client_nv', 1, 1, 1000, 0, now(), NULL);
