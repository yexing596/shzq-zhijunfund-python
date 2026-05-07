import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger

def get_fund_indicator_by_type(indicator, fund_type):

    try:
        query = """
        select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36, 
        {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, fund_type
        from mf_{indicator}
        where end_date = (select max(end_date) from mf_{indicator} where fund_type = '{fund_type}')
        and fund_type = '{fund_type}'
        """.format(indicator=indicator, fund_type=fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_indicator_by_type_date(indicator, fund_type, baseDate):

    try:
        # query = """
        # select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36,
        # {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, fund_type
        # from mf_{indicator}
        # where end_date = '{baseDate}'
        # and fund_type = '{fund_type}'
        # """.format(indicator=indicator, baseDate = baseDate,fund_type=fund_type)

        query = """
                select end_date
                , CASE WHEN ISNULL(rank_1) THEN NULL ELSE {indicator}_1 END {indicator}_1
                , CASE WHEN ISNULL(rank_3) THEN NULL ELSE {indicator}_3 END {indicator}_3
                , CASE WHEN ISNULL(rank_6) THEN NULL ELSE {indicator}_6 END {indicator}_6
                , CASE WHEN ISNULL(rank_12) THEN NULL ELSE {indicator}_12 END {indicator}_12
                , CASE WHEN ISNULL(rank_24) THEN NULL ELSE {indicator}_24 END {indicator}_24
                , CASE WHEN ISNULL(rank_36) THEN NULL ELSE {indicator}_36 END {indicator}_36
                , CASE WHEN ISNULL(rank_60) THEN NULL ELSE {indicator}_60 END {indicator}_60
                , CASE WHEN ISNULL(rank_84) THEN NULL ELSE {indicator}_84 END {indicator}_84
                , CASE WHEN ISNULL(rank_120) THEN NULL ELSE {indicator}_120 END {indicator}_120
                , CASE WHEN ISNULL(rank_week) THEN NULL ELSE {indicator}_week END {indicator}_week
                , CASE WHEN ISNULL(rank_thisyear) THEN NULL ELSE {indicator}_thisyear END {indicator}_thisyear
                , fund_type
                from mf_{indicator}
                where end_date = '{baseDate}'
                and fund_type = '{fund_type}'
                """.format(indicator=indicator, baseDate=baseDate, fund_type=fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_indicator_by_type_date_test(indicator, fund_type, baseDate):

    try:
        # query = """
        # select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36,
        # {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, fund_type
        # from mf_{indicator}
        # where end_date = '{baseDate}'
        # and fund_type = '{fund_type}'
        # """.format(indicator=indicator, baseDate = baseDate,fund_type=fund_type)

        query = """
                select end_date
                , CASE WHEN ISNULL(rank_1) THEN NULL ELSE {indicator}_1 END {indicator}_1
                , CASE WHEN ISNULL(rank_3) THEN NULL ELSE {indicator}_3 END {indicator}_3
                , CASE WHEN ISNULL(rank_6) THEN NULL ELSE {indicator}_6 END {indicator}_6
                , CASE WHEN ISNULL(rank_12) THEN NULL ELSE {indicator}_12 END {indicator}_12
                , CASE WHEN ISNULL(rank_24) THEN NULL ELSE {indicator}_24 END {indicator}_24
                , CASE WHEN ISNULL(rank_36) THEN NULL ELSE {indicator}_36 END {indicator}_36
                , CASE WHEN ISNULL(rank_60) THEN NULL ELSE {indicator}_60 END {indicator}_60
                , CASE WHEN ISNULL(rank_84) THEN NULL ELSE {indicator}_84 END {indicator}_84
                , CASE WHEN ISNULL(rank_120) THEN NULL ELSE {indicator}_120 END {indicator}_120
                , CASE WHEN ISNULL(rank_week) THEN NULL ELSE {indicator}_week END {indicator}_week
                , CASE WHEN ISNULL(rank_thisyear) THEN NULL ELSE {indicator}_thisyear END {indicator}_thisyear
                , fund_type
                from mf_{indicator}
                where end_date = '{baseDate}'
                and fund_type = '{fund_type}'
                """.format(indicator=indicator, baseDate=baseDate, fund_type=fund_type)

        data = pd.read_sql(query, DbUtil.get_conn('tmp'))
        return data
    finally:
        pass

def get_non_monetary_fund_return(return_names, rank_queries):
    try:
        query = """select secucode, end_date, {risk_names}, {rank_names} from mf_interval_return
        where end_date = 
            (select max(end_date) from mf_interval_return) 
        and fund_type not in ('货币市场基金', '短期理财债券基金')
        """.format(risk_names=','.join(return_names), rank_names=','.join(rank_queries))
        return_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return return_rank
    finally:
        pass

def get_non_monetary_fund_return_day(return_names, rank_queries ,baseDate):
    try:
        query = """select secucode, end_date, {risk_names}, {rank_names} from mf_interval_return
        where end_date = '{baseDate}'
        and fund_type not in ('货币市场基金', '短期理财债券基金')
        """.format(risk_names=','.join(return_names), rank_names=','.join(rank_queries), baseDate=baseDate)
        return_rank = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return return_rank
    finally:
        pass

def get_non_monetary_fund_return_day_test(return_names, rank_queries ,baseDate):
    try:
        query = """select secucode, end_date, {risk_names}, {rank_names} from mf_interval_return
        where end_date = '{baseDate}'
        and fund_type not in ('货币市场基金', '短期理财债券基金')
        """.format(risk_names=','.join(return_names), rank_names=','.join(rank_queries), baseDate=baseDate)
        return_rank = pd.read_sql(query, DbUtil.get_conn('tmp'))
        return return_rank
    finally:
        pass

def get_indicators_and_ranking(indicator):
    table_name = 'mf_' + indicator
    try:
        query = "select max(end_date) as end_date from %s" % table_name
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data['end_date'].isnull().all():
            return pd.DataFrame()
        end_date = data['end_date'].iloc[0]
        query = """select secucode, %s, %s, %s, rank_3, rank_6, rank_36,
        rank_all_num_3, rank_all_num_6, rank_all_num_36
        from %s where end_date = '%s'
        """ % (indicator + '_3', indicator + '_6', indicator + '_36', table_name, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_latest_interval_return_by_codes(secucodes):
    query = """
    select ir.secucode, ir.end_date, ir.interval_return_week, ir.interval_return_1, 
    ir.interval_return_3, ir.interval_return_6, ir.interval_return_12, ir.interval_return_24, ir.interval_return_36, 
    ir.interval_return_60, ir.interval_return_84, ir.interval_return_120, ir.interval_return_all
    from mf_interval_return as ir
    right join 
    (
    select secucode, max(end_date) end_date
    from mf_interval_return
    where secucode in %s
    and end_date > DATE_SUB(CURDATE(), INTERVAL 1 MONTH)
    group by secucode) as md
    on ir.secucode = md.secucode
    and ir.end_date = md.end_date
    and ir.secucode in %s
    """ % (str(tuple(secucodes)).replace(',)', ')'), str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_interval_return_by_date(secucode, end_date):
    query = """SELECT secucode SecuCode, end_date EndDate, interval_return_week interval_return_0p25, 
                interval_return_thisyear interval_return_0, interval_return_1, interval_return_3,    
                interval_return_6, interval_return_12, interval_return_36, interval_return_60, interval_return_84,
                interval_return_120, interval_return_all,
                rank_week rank_0p25, rank_thisyear rank_0, rank_1, rank_3, rank_6, rank_12, rank_36, 
                rank_60, rank_84, rank_120, rank_all_num_week rank_all_num_0p25, rank_all_num_thisyear rank_all_num_0, rank_all_num_1, 
                rank_all_num_3, rank_all_num_6, rank_all_num_12, rank_all_num_36, rank_all_num_60, rank_all_num_84, 
                rank_all_num_120, fund_type
                FROM mf_interval_return
                where secucode = '%s'
                and end_date <= '%s'
                order by end_date desc 
                limit 1
            """ % (secucode, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_fund_indicator_by_type_and_date(indicator, fund_type, date):

    try:
        query = """
        select secucode, end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36, 
        {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, fund_type
        from mf_{indicator}
        where end_date = '{end_date}'
        and fund_type = '{fund_type}'
        """.format(indicator=indicator, end_date=date, fund_type=fund_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_indicator_by_date(indicator, date):

    try:
        query = """
        select end_date, {indicator}_1, {indicator}_3, {indicator}_6, {indicator}_12, {indicator}_24, {indicator}_36, 
        {indicator}_60, {indicator}_84,{indicator}_120, {indicator}_week, {indicator}_thisyear, fund_type
        from mf_{indicator}
        where end_date = '{date}'
        """.format(indicator=indicator, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_indicator_by_date_secucode(secucode,period, date):

    try:
        if period == 'all':
            query = """
            SELECT secucode,end_date,'interval_return' AS indicator,interval_return_{period} AS indicator_value FROM `mf_interval_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'annual_return' AS indicator,annual_return_{period} AS indicator_value FROM `mf_annual_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_interval_return' AS indicator,ex_interval_return_{period} AS indicator_value FROM `mf_ex_interval_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_annual_return' AS indicator,ex_annual_return_{period} AS indicator_value FROM `mf_ex_annual_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'volatility' AS indicator,volatility_{period} AS indicator_value FROM `mf_volatility` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_volatility' AS indicator,non_volatility_{period} AS indicator_value FROM `mf_non_volatility` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'sharpe' AS indicator,sharpe_{period} AS indicator_value FROM `mf_sharpe` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_sharpe' AS indicator,non_sharpe_{period} AS indicator_value FROM `mf_non_sharpe` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'down_std' AS indicator,down_std_{period} AS indicator_value FROM `mf_down_std` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_down_std' AS indicator,non_down_std_{period} AS indicator_value FROM `mf_non_down_std` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown' AS indicator,maximum_drawdown_{period} AS indicator_value FROM `mf_maximum_drawdown` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown_recovery_days_number' AS indicator,maximum_drawdown_recovery_days_number_{period} AS indicator_value FROM `mf_maximum_drawdown_recovery_days_number` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown_recovery_weeks_number' AS indicator,maximum_drawdown_recovery_weeks_number_{period} AS indicator_value FROM `mf_maximum_drawdown_recovery_weeks_number` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown_recovery_months_number' AS indicator,maximum_drawdown_recovery_months_number_{period} AS indicator_value FROM `mf_maximum_drawdown_recovery_months_number` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'sortino' AS indicator,sortino_{period} AS indicator_value FROM `mf_sortino` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_sortino' AS indicator,non_sortino_{period} AS indicator_value FROM `mf_non_sortino` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'jensens' AS indicator,jensens_{period} AS indicator_value FROM `mf_jensens` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_jensens' AS indicator,non_jensens_{period} AS indicator_value FROM `mf_non_jensens` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'beta' AS indicator,beta_{period} AS indicator_value FROM `mf_beta` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'treynor' AS indicator,treynor_{period} AS indicator_value FROM `mf_treynor` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_treynor' AS indicator,non_treynor_{period} AS indicator_value FROM `mf_non_treynor` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'calmar' AS indicator,calmar_{period} AS indicator_value FROM `mf_calmar` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_calmar' AS indicator,non_calmar_{period} AS indicator_value FROM `mf_non_calmar` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'tracking_error' AS indicator,tracking_error_{period} AS indicator_value FROM `mf_tracking_error` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_tracking_error' AS indicator,non_tracking_error_{period} AS indicator_value FROM `mf_non_tracking_error` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'information_ratio' AS indicator,information_ratio_{period} AS indicator_value FROM `mf_information_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_information_ratio' AS indicator,non_information_ratio_{period} AS indicator_value FROM `mf_non_information_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'m2' AS indicator,m2_{period} AS indicator_value FROM `mf_m2` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'capture_rate_upside' AS indicator,capture_rate_upside_{period} AS indicator_value FROM `mf_capture_rate_upside` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'capture_rate_downside' AS indicator,capture_rate_downside_{period} AS indicator_value FROM `mf_capture_rate_downside` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'positive_ratio' AS indicator,positive_ratio_{period} AS indicator_value FROM `mf_positive_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'positive_level' AS indicator,positive_level_{period} AS indicator_value FROM `mf_positive_level` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_positive_ratio' AS indicator,ex_positive_ratio_{period} AS indicator_value FROM `mf_ex_positive_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_positive_level' AS indicator,ex_positive_level_{period} AS indicator_value FROM `mf_ex_positive_level` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'new_high_num' AS indicator,new_high_num_{period} AS indicator_value FROM `mf_new_high_num` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'new_high_probability' AS indicator,new_high_probability_{period} AS indicator_value FROM `mf_new_high_probability` WHERE end_date = '{date}' AND secucode = '{secucode}'

            """.format(period=period,secucode=secucode, date=date)
        else:
            query = """
            SELECT secucode,end_date,'interval_return' AS indicator,interval_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_interval_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'annual_return' AS indicator,annual_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_annual_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_interval_return' AS indicator,ex_interval_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_ex_interval_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_annual_return' AS indicator,ex_annual_return_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_ex_annual_return` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'volatility' AS indicator,volatility_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_volatility` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_volatility' AS indicator,non_volatility_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_volatility` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'sharpe' AS indicator,sharpe_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_sharpe` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_sharpe' AS indicator,non_sharpe_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_sharpe` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'down_std' AS indicator,down_std_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_down_std` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_down_std' AS indicator,non_down_std_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_down_std` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown' AS indicator,maximum_drawdown_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_maximum_drawdown` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown_recovery_days_number' AS indicator,maximum_drawdown_recovery_days_number_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_maximum_drawdown_recovery_days_number` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown_recovery_weeks_number' AS indicator,maximum_drawdown_recovery_weeks_number_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_maximum_drawdown_recovery_weeks_number` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'maximum_drawdown_recovery_months_number' AS indicator,maximum_drawdown_recovery_months_number_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_maximum_drawdown_recovery_months_number` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'sortino' AS indicator,sortino_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_sortino` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_sortino' AS indicator,non_sortino_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_sortino` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'jensens' AS indicator,jensens_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_jensens` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_jensens' AS indicator,non_jensens_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_jensens` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'beta' AS indicator,beta_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_beta` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'treynor' AS indicator,treynor_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_treynor` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_treynor' AS indicator,non_treynor_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_treynor` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'calmar' AS indicator,calmar_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_calmar` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_calmar' AS indicator,non_calmar_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_calmar` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'tracking_error' AS indicator,tracking_error_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_tracking_error` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_tracking_error' AS indicator,non_tracking_error_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_tracking_error` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'information_ratio' AS indicator,information_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_information_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'non_information_ratio' AS indicator,non_information_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_non_information_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'m2' AS indicator,m2_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_m2` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'capture_rate_upside' AS indicator,capture_rate_upside_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_capture_rate_upside` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'capture_rate_downside' AS indicator,capture_rate_downside_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_capture_rate_downside` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'positive_ratio' AS indicator,positive_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_positive_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'positive_level' AS indicator,positive_level_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_positive_level` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_positive_ratio' AS indicator,ex_positive_ratio_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_ex_positive_ratio` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'ex_positive_level' AS indicator,ex_positive_level_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_ex_positive_level` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'new_high_num' AS indicator,new_high_num_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_new_high_num` WHERE end_date = '{date}' AND secucode = '{secucode}'
            UNION SELECT secucode,end_date,'new_high_probability' AS indicator,new_high_probability_{period} AS indicator_value,rank_{period} as `rank`,rank_all_num_{period} as rank_all FROM `mf_new_high_probability` WHERE end_date = '{date}' AND secucode = '{secucode}'
    
            """.format(period=period,secucode=secucode, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_index_indicator_by_date_code(code,period, date):

    try:
        query = """
        SELECT * FROM `index_indicators` where period = '{period}' and code ='{code}' and EndDate = '{date}'
        """.format(period=period,code=code, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_indicator_mean_by_date_secucode(secucode,period, date):

    try:
        query = """
            SELECT a.* FROM 
            (
            SELECT * FROM `mf_indicator_mean` WHERE end_date = '{date}' AND period = '{period}'
            )a 
            INNER JOIN
            (
            SELECT * FROM fund_type_orig WHERE secucode = '{secucode}'
            )b
            ON a.fund_type=b.third_class_type
        """.format(period=period,secucode=secucode, date=date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass