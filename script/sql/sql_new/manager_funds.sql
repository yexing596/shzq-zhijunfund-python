CREATE TABLE zhijunfund.manager_funds (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
    manager_name            varchar(100)       NOT NULL         comment '基金经理名称',
    info_date               datetime           NULL             comment '信息发布日期',
    fund_code               varchar(30)        NULL             comment '基金交易代码',
    post_name               int(11)            NULL             comment '职位名称',
    incumbent               tinyint(3)         NULL             comment '在任与否',
    accession_date          datetime           NULL             comment '到任日期',
    dimission_date          datetime           NULL             comment '离任日期',
    management_time         int(11)            NULL             comment '任职天数',
    performance             decimal(18, 6)     NULL             comment '任职期间基金净值增长率',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Manager_Fund_Accession (manager_code, fund_code, accession_date),
    KEY         Manager_Index (manager_code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
