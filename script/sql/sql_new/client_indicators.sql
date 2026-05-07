create table zhijunfund.client_indicators
(
    id                bigint(30)                          not null auto_increment comment 'ID',
    user_id           bigint(30)                          null comment '用户id',
    client_id         bigint(30)                          null comment '客户id',
    interval_return   decimal(18, 6)                      null comment '区间收益率',
    maximum_drawdown  decimal(18, 6)                      null comment '最大回撤',
    update_time       timestamp default CURRENT_TIMESTAMP null on update CURRENT_TIMESTAMP comment '修改时间',
    jsid              bigint                              null,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Client_Index (user_id, client_id),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('client_indicators', 1, 1, 1000, 0, now(), NULL);
