create table zhijunfund.index_yearly_ret
(
    id            bigint auto_increment comment 'id'
        primary key,
    index_code    varchar(30)                         not null comment '指数代码',
    end_date      datetime                            not null comment '交易日',
    year          int(4)                              null comment '年',
    yearly_return decimal(18, 6)                      null comment '年度收益率',
    update_time   timestamp default CURRENT_TIMESTAMP not null on update CURRENT_TIMESTAMP comment '更新时间',
    jsid          bigint                              not null,
    constraint IndexCode_EndDate
        unique (index_code, end_date),
    constraint IndexCode_Year
        unique (index_code, year),
    constraint JSID
        unique (jsid)
);

create index IndexCode_Index
    on zhijunfund.index_yearly_ret (index_code);

INSERT INTO `zhijunfund`.`t_sys_seq`(`name`, `value`, `begin`, `step`, `version`, `update_time`, `remark`) VALUES ('index_yearly_ret', 1, 1, 1000, 0, now(), NULL);
