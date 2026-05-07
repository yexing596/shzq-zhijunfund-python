CREATE TABLE zhijunfund.stock_industry (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    innercode               int(11)            NOT NULL         comment '内部编码',
    secucode                varchar(30)        NULL             comment '交易代码',
    name_abbr               varchar(100)       NULL             comment '资产简称',
    standard                int(11)            NULL             comment '行业分类标准',
    first_industry          varchar(100)       NULL             comment '行业名称',
    second_industry         varchar(100)       NULL             comment '二级行业名称',
    third_industry          varchar(100)       NULL             comment '三级级行业名称',
    fourth_industry         varchar(100)       NULL             comment '四级行业名称',
    secumarket              int(10)            NULL             comment '证券市场',
    listed_sector           int(10)            NULL             comment '上市板块',
    listed_state            tinyint(4)         NULL             comment '上市状态',
    info_date             datetime           NULL             comment '更新时间',
    update_time             timestamp           NOT NULL         comment '插入时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    KEY         (secucode),
    KEY         (innercode),
    KEY         (info_date),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('stock_industry', 1, 1, 1000, 0, now(), NULL);
