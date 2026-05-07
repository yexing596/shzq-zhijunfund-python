CREATE TABLE zhijunfund.good_fund_pools (
    id                          bigint(20)         NOT NULL         AUTO_INCREMENT  comment 'id',
    Version                     varchar(20)        NOT NULL,
    Pub_day                     datetime           NOT NULL,
    InnerCode                   int(11)            NOT NULL,
    SecuCode                    varchar(10)        NOT NULL,
    MainCode                    varchar(10)        NOT NULL,
    ChiName                     varchar(100)       NOT NULL,
    Stars                       tinyint(4)         NOT NULL,
    fund_type                   text               NOT NULL,
    fund_type_2                 text               NULL,
    section                     text               NULL,
    style                       text               NULL,
    theme                       text               NULL,
    update_time                 timestamp          NOT NULL         comment '更新时间'  DEFAULT  CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    jsid                        bigint(20)         NOT NULL,
    UNIQUE KEY (InnerCode, SecuCode, Pub_day),
    UNIQUE KEY JSID (jsid),
    KEY        (SecuCode, Pub_day),
    KEY        (InnerCode, Pub_day),
    KEY        (InnerCode),
    KEY        (SecuCode),
    KEY        (Pub_day),
    PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8;
commit;


ALTER TABLE mf_alpha_1
    ADD        alpha_0                 decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_alpha_2
    ADD        alpha_0                 decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_annual_return_1
    ADD        annual_return_0         decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_annual_return_2
    ADD        annual_return_0         decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_avg_drawdown_1
    ADD        avg_drawdown_0          decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_avg_drawdown_2
    ADD        avg_drawdown_0          decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_beta_1
    ADD        beta_0                  decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_beta_2
    ADD        beta_0                  decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_down_std_1
    ADD        down_std_0              decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_down_std_2
    ADD        down_std_0              decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_annual_return_1
    ADD        ex_annual_return_0      decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_annual_return_2
    ADD        ex_annual_return_0      decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_down_std_1
    ADD        ex_down_std_0           decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_down_std_2
    ADD        ex_down_std_0           decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_kurtosis_1
    ADD        ex_kurtosis_0           decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_kurtosis_2
    ADD        ex_kurtosis_0           decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_positive_ratio_1
    ADD        ex_positive_ratio_0     decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_positive_ratio_2
    ADD        ex_positive_ratio_0     decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_skewness_1
    ADD        ex_skewness_0           decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_skewness_2
    ADD        ex_skewness_0           decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_volatility_1
    ADD        ex_volatility_0         decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_ex_volatility_2
    ADD        ex_volatility_0         decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_information_ratio_1
    ADD        information_ratio_0     decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_information_ratio_2
    ADD        information_ratio_0     decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_interval_return_1
    ADD        interval_return_0       decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_interval_return_2
    ADD        interval_return_0       decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_kurtosis_1
    ADD        kurtosis_0              decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_kurtosis_2
    ADD        kurtosis_0              decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_maximum_drawdown_1
    ADD        maximum_drawdown_0      decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_maximum_drawdown_2
    ADD        maximum_drawdown_0      decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_positive_ratio_1
    ADD        positive_ratio_0        decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_positive_ratio_2
    ADD        positive_ratio_0        decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_return_to_drawdown_1
    ADD        return_to_drawdown_0    decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_return_to_drawdown_2
    ADD        return_to_drawdown_0    decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_sharpe_1
    ADD        sharpe_0                decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_sharpe_2
    ADD        sharpe_0                decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_skewness_1
    ADD        skewness_0              decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_skewness_2
    ADD        skewness_0              decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_sortino_1
    ADD        sortino_0               decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_sortino_2
    ADD        sortino_0               decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_treynor_1
    ADD        treynor_0               decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_treynor_2
    ADD        treynor_0               decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_var_1
    ADD        var_0                   decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_var_2
    ADD        var_0                   decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_volatility_1
    ADD        volatility_0            decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;


ALTER TABLE mf_volatility_2
    ADD        volatility_0            decimal(10, 6)        ,
    ADD        rank_0                  int(10)               ,
    ADD        rank_all_num_0          int(10)               ;

commit;
