CREATE TABLE zhijunfund.mfm_tracking_error (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'ID',
    manager_code                bigint(20)         NOT NULL         comment '所属人员代码',
    manager_name                varchar(100)       NOT NULL         comment '基金经理名称',
    end_date                    datetime           NOT NULL         comment '日期',
    tracking_error_1            decimal(18, 6)     NULL             comment '近1年跟踪误差',
    tracking_error_3            decimal(18, 6)     NULL             comment '近3年跟踪误差',
    tracking_error_5            decimal(18, 6)     NULL             comment '近5年跟踪误差',
    rank_1                      int(10)            NULL             comment '近1年跟踪误差排名分子',
    rank_3                      int(10)            NULL             comment '近3年跟踪误差排名分子',
    rank_5                      int(10)            NULL             comment '近5年跟踪误差排名分子',
    rank_all_num_1              int(10)            NULL             comment '近1年跟踪误差排名分母',
    rank_all_num_3              int(10)            NULL             comment '近3年跟踪误差排名分母',
    rank_all_num_5              int(10)            NULL             comment '近5年跟踪误差排名分母',
    manager_type                tinyint(4)         NULL             comment '基金经理类型',
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY  JSID (jsid),
    UNIQUE KEY  Manager_Date (manager_code, end_date),
    KEY         Manager_Index (manager_code),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;


INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('mfm_tracking_error', 1, 1, 1000, 0, now(), NULL);
