CREATE TABLE zhijunfund.qdii_keyfund (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    secucode                varchar(30)        NOT NULL         comment '基金交易代码',
    info_date               datetime           NULL             comment '信息发布日期',
    report_date             datetime           NOT NULL         comment '报告期',
    fund_name               varchar(250)       NULL             comment '基金名称',
    fund_type               varchar(50)        NULL             comment '基金分类',
    operate_type            varchar(50)        NULL             comment '运作方式',
    market_value            decimal(19, 4)     NULL             comment '市值(元)',
    ratio_nv                decimal(18, 6)     NULL             comment '占资产净值比例',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Code_Date_Fund (secucode, report_date, fund_name),
    KEY         Code_Date (secucode, report_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('qdii_keyfund', 1, 1, 1000, 0, now(), NULL);
