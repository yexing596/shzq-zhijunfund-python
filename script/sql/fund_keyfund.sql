CREATE TABLE zhijunfund.fund_keyfund (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    info_date               datetime           NULL             comment '信息发布日期',
    report_date             datetime           NOT NULL         comment '报告期',
    fund_code               varchar(30)        NULL             comment '基金代码',
    first_class_type        varchar(100)       NULL             comment '基金一级分类',
    second_class_type       varchar(100)       NULL             comment '基金二级分类',
    third_class_type        varchar(100)       NULL             comment '基金三级分类',
    shares                  decimal(18, 4)     NULL             comment '持有数量(份)',
    shares_change           decimal(18)        NULL             comment '较上期持仓量变动',
    changes                 varchar(30)        NULL             comment '较上期变化',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    if_manager_fund         int(11)            NULL             comment '是否管理人及关联方管理基金',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Fund (secucode, report_date, fund_code),
    KEY         SecuCode_Index (secucode),
    KEY         Code_Date (secucode, report_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('fund_keyfund', 1, 1, 1000, 0, now(), NULL);
