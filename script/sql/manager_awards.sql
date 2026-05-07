CREATE TABLE zhijunfund.manager_awards (
    id                      bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    info_date               datetime           NULL             comment '信息发布日期',
    appraisal_org_code      int(11)            NULL             comment '评奖单位代码',
    appraisal_org           varchar(100)       NULL             comment '评奖单位',
    year                    datetime           NULL             comment '获奖年度',
    fund_code               varchar(30)        NULL             comment '基金交易代码',
    company_code            int(11)            NULL             comment '基金公司代码',
    winner_type             int(11)            NULL             comment '获奖对象',
    manager_name            varchar(100)       NULL             comment '基金经理',
    manager_code            bigint(20)         NOT NULL         comment '所属人员代码',
    award_code              int(11)            NULL             comment '奖项代码',
    award_name              varchar(300)       NULL             comment '奖项名称',
    update_time             timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                    bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  ManagerAward (appraisal_org_code, year, award_code, winner_type, fund_code, company_code, manager_code),
    KEY         Org_Year_Award_Type (appraisal_org_code, year, award_code, winner_type),
    KEY         Org_Manager (appraisal_org_code, manager_code),
    KEY         Award_Manager (award_code, manager_code),
    KEY         Manager_Index (manager_code),
    KEY         Name_Index (manager_name),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('manager_awards', 1, 1, 1000, 0, now(), NULL);
