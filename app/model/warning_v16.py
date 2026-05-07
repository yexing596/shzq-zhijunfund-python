import pandas as pd
import numpy as np
from app.utils import *


# 基金风险预警
def save_warning_data(request_id, type):
    # 昨日数据
    query = """select InnerCode, Start_Date, End_Date yes, event from fund_warning where End_Date = (
    select max(End_Date) from fund_warning)"""
    warnings_yes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if pd.offsets.date.today().isocalendar()[2] in [7, 1]:
        return 'weekend'
    # 新数据
    warnings_new, today = get_fund_warnings()
    warnings_today = warnings_yes.merge(warnings_new, on='InnerCode', how='outer')
    # 更新数据
    warnings_today.loc[warnings_today['event_new'].isna(), 'End_Date'] = warnings_today['yes']
    warnings_today.loc[~warnings_today['event_new'].isna(), 'End_Date'] = today
    warnings_today.loc[warnings_today['event'].isna(), 'Start_Date'] = today
    warnings_today.loc[warnings_today['event'].isna(), 'event'] = warnings_today['event_new']
    DbHandleUtil.save('fund_warning', warnings_today[['InnerCode', 'Start_Date', 'End_Date', 'event', 'description']])
    return 'success'


def get_fund_warnings():
    stock_return3, today = get_top10_warning()
    change_m = get_manager_warning()
    large_ret = get_return_warning()
    last_return_ret = get_last_return_warning()
    apply_redeem = get_apply_redeem_warning()
    alls = pd.concat(
        [stock_return3[['InnerCode', 'event_new']], change_m, large_ret[['InnerCode', 'event_new']],
         last_return_ret[['InnerCode', 'event_new']], apply_redeem[['InnerCode', 'event_new', 'description']]])
    return alls, today


def get_top10_warning():
    # 前十大持仓风险
    query = """
    select code stock_code, event event_new, End_Date 
    from zhijunfund.stock_warning
    where event in (1, 2) and End_Date = '{date}'"""
    stock_return3 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    today = stock_return3['End_Date'][0]
    query = """select fk.*, fi.InnerCode from (select mf.secucode, mf.report_date, mf.stock_code, mf.ratio_nv from fund_keystock mf
    inner join (select secucode, max(report_date) d from fund_keystock where report_date <= '{last}'
    group by secucode) mf1 on mf.secucode = mf1.secucode and mf.report_date = mf1.d) fk
    left join fund_information fi 
    on fk.secucode = fi.SecuCode
    """.format(last=pd.offsets.date.today())
    top10_stock_risk = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    last2_quarter = pd.offsets.date.today() - 2 * pd.offsets.QuarterEnd()
    top10_stock_risk = top10_stock_risk[top10_stock_risk['ReportDate'] >= last2_quarter]
    top10_stock_risk = top10_stock_risk.groupby('secucode').apply(
        lambda x: x.sort_values('ratio_nv').iloc[:10]).reset_index(drop=True)
    top10_stock_risk = top10_stock_risk.merge(stock_return3, on='stock_code', how='inner')
    if top10_stock_risk.empty:
        return pd.DataFrame(), np.nan
    top10_stock_risk = top10_stock_risk[['InnerCode', 'event_new', 'End_Date']].drop_duplicates()
    return top10_stock_risk, today


def get_manager_warning():
    query = """select InnerCode from fund_labels where label = '近3个月变更过基金经理' and EndDate = (
    select max(EndDate) from fund_labels)"""
    change_m = pd.read_sql(query, DbUtil.get_conn())
    change_m['event_new'] = 3
    return change_m


def get_return_warning():
    query = """select InnerCode, interval_return_0p25 from mf_interval_return_1 where (interval_return_0p25 >= 0.1
    or interval_return_0p25 <= - 0.1) and EndDate = (select max(EndDate) from mf_interval_return_1)"""
    large_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if large_ret.empty:
        large_ret = pd.DataFrame(columns=['InnerCode', 'interval_return_0p25', 'event_new'])
        return large_ret
    large_ret.loc[large_ret['interval_return_0p25'] >= 0.1, 'event_new'] = 4
    large_ret.loc[large_ret['interval_return_0p25'] <= -0.1, 'event_new'] = 5
    return large_ret


def get_last_return_warning():
    query = """select distinct innercode InnerCode from zhijunfund.mf_return_orig where (EXP(complex_log_return) - 1 >= 0.08
    or EXP(complex_log_return) - 1 <= -0.08) and end_date >= (select max(TradingDate) from QT_TradingDayNew
    where TradingDate < '{today}' and SecuMarket in (83, 90) and IfTradingDay = 1)""".format(
        today=pd.offsets.date.today() - pd.DateOffset(days=7))
    last_large_ret = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if last_large_ret.empty:
        last_large_ret = pd.DataFrame(columns=['InnerCode', 'event_new'])
        return last_large_ret
    last_large_ret['event_new'] = 8
    return last_large_ret


def get_apply_redeem_warning():
    # 大额申购赎回
    query = """select mf.InnerCode, (mf.ApplyingShares - mf.RedeemShares) / mf.StartShares ratio,
    mf.InfoPublDate description from MF_SharesChange mf inner join zhijunfund.fund_information fi
    on mf.InnerCode = fi.InnerCode where fi.StartDate <= '{last0}' and mf.StartShares >= 10000000
    and ((mf.ApplyingShares - mf.RedeemShares) / mf.StartShares >= 20
    or (mf.ApplyingShares - mf.RedeemShares) / mf.StartShares <= - 0.7) and mf.StatPeriod = 3 and mf.EndDate = '{last}'
    """.format(last=pd.offsets.date.today() - pd.offsets.QuarterEnd(),
               last0=pd.offsets.date.today() - 2 * pd.offsets.QuarterEnd() - 2 * pd.DateOffset(months=2))
    apply_redeem = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if apply_redeem.empty:
        apply_redeem = pd.DataFrame(columns=['InnerCode', 'ratio', 'description', 'event_new'])
        return apply_redeem
    apply_redeem.loc[apply_redeem['ratio'] >= 20, 'event_new'] = 6
    apply_redeem.loc[apply_redeem['ratio'] <= - 0.7, 'event_new'] = 7
    apply_redeem['description'] = apply_redeem['description'].apply(lambda x: x.strftime('%Y-%m-%d'))
    return apply_redeem


# %%
# 股票风险预警
def update_stock_warnings(request_id, type):
    update_stock_return3_warnings()
    return 'success'


def get_stock_return3_warnings():
    # 计算今日风险事件
    query = """select code, date, simple_return from stock_daily_quote where date >= (
    select min(d.d) from (select distinct date d from stock_daily_quote order by date desc limit 3) d)"""
    stock_return3 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if stock_return3.empty:
        stock_return3 = pd.DataFrame(columns=['code', 'date', 'simple_return', 'event_new'])
        return stock_return3, np.nan
    dates3 = sorted(stock_return3.drop_duplicates(['date'])['date'].to_list())
    stock_return3 = stock_return3.groupby('code')['simple_return'].apply(lambda x: (1+x).prod() - 1).reset_index()
    stock_return3.loc[stock_return3['simple_return'] >= 0.2, 'event_new'] = 1
    stock_return3.loc[stock_return3['simple_return'] <= - 0.2, 'event_new'] = 2
    stock_return3 = stock_return3.dropna(subset=['event_new'])
    stock_return3['simple_return'] = stock_return3['simple_return'].apply(lambda x: str(round(x, 6)))
    return stock_return3, dates3


def update_stock_return3_warnings():
    # 计算今日风险事件
    return3_warnings, dates3 = get_stock_return3_warnings()
    # 取昨日风险事件，合并
    query = """select code, Start_Date, event, description from stock_warning
    where End_Date = '{end}' and event in (1, 2)""".format(end=dates3[1])
    warnings_yes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    warnings_today = warnings_yes.merge(return3_warnings, on='code', how='outer')
    # 更新事件，及对应日期
    warnings_today.loc[warnings_today['event_new'].isna(), 'End_Date'] = dates3[1]
    warnings_today.loc[warnings_today['event'].isna(), 'Start_Date'] = dates3[2]
    warnings_today.loc[~warnings_today['event_new'].isna(), 'event'] = warnings_today['event_new']
    warnings_today.loc[~warnings_today['simple_return'].isna(), 'description'] = warnings_today['simple_return']
    warnings_today['End_Date'] = warnings_today['End_Date'].fillna(dates3[2])
    warnings_today = warnings_today[['code', 'Start_Date', 'End_Date', 'event', 'description']]
    DbHandleUtil.save('stock_warning', warnings_today)

