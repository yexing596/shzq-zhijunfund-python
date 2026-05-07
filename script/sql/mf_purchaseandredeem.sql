
#
CREATE TABLE zhijunfund.mf_purchaseandredeem (
  id                                   bigint(20)          NOT NULL            AUTO_INCREMENT COMMENT 'ID',
  end_date                             datetime            NOT NULL            COMMENT '截止日期',
  secucode                             varchar(30)         NOT NULL            COMMENT '基金交易代码',
  redeem_type                          varchar(100)        NULL                COMMENT '	赎回状态',
  applying_type     	                 varchar(100)        NULL                COMMENT '申购状态',
  large_applying_max                   decimal(19, 2)      NULL                COMMENT '基金大额申购上限(元)',
  if_inside_trade        	             varchar(100)        NULL                COMMENT '是否场内交易',
  update_time         timestamp           NOT NULL DEFAULT    CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  jsid                bigint(20)          NOT NULL,
  UNIQUE KEY jsid (jsid),
  UNIQUE KEY secucode_end_date (secucode, end_date),
  KEY secucode (secucode),
  KEY end_date (end_date),
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mf_purchaseandredeem', 1, 1, 1000, 0, now(), NULL)
