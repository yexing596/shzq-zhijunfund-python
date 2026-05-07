import pandas as pd
import numpy as np
from app.utils import *
from app.common.log import logger
from app.repository.fund_information import get_fund_innercodes
from datetime import datetime


def save_warning_data(request_id, type):
    # 昨日数据
    query = """select InnerCode, End_Date from fund_warning where End_Date = (select max(End_Date) from fund_warning)"""
    warnings_yes = pd.read_sql(query, DbUtil.get_conn())
    #warnings_yes = pd.DataFrame()
    if warnings_yes.empty:
        start = pd.to_datetime('2021-11-24')
    else:
        start = warnings_yes['End_Date'].iloc[0]
    for i in pd.date_range(start, pd.to_datetime('today').date())[1:-1]:
        if i.isocalendar()[2] in [6, 7]:
            continue
        logger.info('update fund warning of date: %s' % i)
        update_fund_warnings(i)
    return 'success'


def update_fund_warnings(date):
    warnings_new, today = get_fund_warnings(date)
    logger.info('number of new warnings: %s' % (len(warnings_new)))
    if warnings_new.empty:
        return
    query = """select InnerCode, Start_Date, End_Date yes, event from zhijunfund.fund_warning where End_Date = (
    select max(TradingDate) from QT_TradingDayNew where TradingDate < '{end}' and SecuMarket in (83, 90)
    and IfTradingDay = 1) and event in (1, 2)""".format(end=date)
    warnings_yes = pd.read_sql(query, DbUtil.get_conn('jydb'))
    warnings = []
    for k in range(1, 9):
        sub_warnings_yes = warnings_yes[warnings_yes['event'] == k]
        sub_warnings_new = warnings_new[warnings_new['event_new'] == k]
        if sub_warnings_new.empty:
            continue
        warnings_today = sub_warnings_yes.merge(sub_warnings_new, on='InnerCode', how='outer')
        warnings_today.loc[warnings_today['event_new'].isna(), 'End_Date'] = warnings_today['yes']
        warnings_today.loc[~warnings_today['event_new'].isna(), 'End_Date'] = today
        warnings_today.loc[warnings_today['event'].isna(), 'Start_Date'] = today
        warnings_today.loc[~warnings_today['event_new'].isna(), 'event'] = warnings_today['event_new']
        warnings.append(warnings_today)
    if len(warnings) > 0:
        warnings = pd.concat(warnings)
        logger.info('number of fund_warnings: %s' % (len(warnings)))
        DbHandleUtil.save('fund_warning', warnings[['InnerCode', 'Start_Date', 'End_Date', 'event', 'description']])


def get_fund_warnings(date):
    stock_return3, today = get_top10_warning(date)
    if stock_return3.empty:
        return pd.DataFrame(columns=['InnerCode', 'event_new', 'description']), today
    change_m = get_manager_warning()
    large_ret = get_return_warning(date)
    last_return_ret = get_last_return_warning(date)
    apply_redeem = get_apply_redeem_warning()
    alls = pd.concat(
        [stock_return3[['InnerCode', 'event_new']], change_m, large_ret[['InnerCode', 'event_new']],
         last_return_ret[['InnerCode', 'event_new']], apply_redeem[['InnerCode', 'event_new', 'description']]])
    return alls, today


def get_top10_warning(date):
    # 前十大持仓风险
    query = """
        select code stock_code, event event_new, End_Date 
        from stock_warning
        where event in (1, 2) and End_Date = '{date}'
        """.format(date=date)
    stock_return3 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if stock_return3.empty:
        return pd.DataFrame(columns=['InnerCode', 'event_new', 'End_Date']), np.nan

    query = """
        select mf.secucode, mf.report_date, mf.stock_code, mf.ratio_nv from fund_keystock mf
        inner join (select secucode, max(report_date) d from fund_keystock where report_date <= '{last}'
        group by secucode) mf1 
        on mf.secucode = mf1.secucode 
        and mf.report_date = mf1.d
        """.format(last=date)
    top10_stock_risk = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    last2_quarter = date - 2 * pd.offsets.QuarterEnd()
    top10_stock_risk = top10_stock_risk[top10_stock_risk['report_date'] >= last2_quarter]

    top10_stock_risk = top10_stock_risk.merge(stock_return3, on='stock_code', how='inner')
    funds = top10_stock_risk['secucode'].unique().tolist()
    if len(funds) == 0:
        return pd.DataFrame(), np.nan
    fund_info = get_fund_innercodes(funds)
    fund_info = fund_info.rename(columns={'SecuCode': 'secucode'})
    top10_stock_risk = top10_stock_risk.merge(fund_info[['InnerCode', 'secucode']], on='secucode', how='left')
    top10_stock_risk = top10_stock_risk[['InnerCode', 'event_new', 'End_Date']].drop_duplicates()
    top10_stock_risk = top10_stock_risk.dropna(subset=['InnerCode'])
    if not len(top10_stock_risk) == 0:
        today = top10_stock_risk['End_Date'][0]
    else:
        today = np.nan
    return top10_stock_risk, today


def get_manager_warning():
    query = """select InnerCode from fund_labels_zj where label = '近3个月变更过基金经理'
    """
    change_m = pd.read_sql(query, DbUtil.get_conn())
    change_m['event_new'] = 3
    return change_m


def get_return_warning(date):
    query = """select fi.InnerCode, ir.interval_return_week from mf_interval_return ir 
    join fund_information fi on fi.SecuCode = ir.secucode
    where (ir.interval_return_week >= 0.1
    or ir.interval_return_week <= - 0.1) and ir.end_date = '{today}'""".format(today=date)
    large_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if large_ret.empty:
        large_ret = pd.DataFrame(columns=['InnerCode', 'interval_return_week', 'event_new'])
        return large_ret
    large_ret.loc[large_ret['interval_return_week'] >= 0.1, 'event_new'] = 4
    large_ret.loc[large_ret['interval_return_week'] <= -0.1, 'event_new'] = 5
    return large_ret


def get_last_return_warning(date):
    query = """select InnerCode, complex_log_return from zhijunfund.mf_return_orig where end_date >= (select min(m.d) from (
        select TradingDate d from QT_TradingDayNew where TradingDate <= '{date}' and SecuMarket in (83, 90)
        and IfTradingDay = 1 order by TradingDate desc limit 3) m) and end_date <= '{date}'""".format(date=date)
    last_large_ret = pd.read_sql(query, DbUtil.get_conn('jydb'))
    if last_large_ret.empty:
        last_large_ret = pd.DataFrame(columns=['InnerCode', 'event_new'])
        return last_large_ret
    last_large_ret = last_large_ret[
        (last_large_ret['complex_log_return'] > np.log(1.08)) | (last_large_ret['complex_log_return'] < - np.log(1.08))]
    last_large_ret['event_new'] = 8
    last_large_ret = last_large_ret.drop_duplicates()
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
    query = """select code, Start_Date, End_Date yes, event from stock_warning where End_Date = (
    select max(End_Date) from stock_warning)"""
    warnings_yes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if warnings_yes.empty:
        start = pd.to_datetime('2021-11-24')
    else:
        start = warnings_yes['yes'].iloc[0]
    for i in pd.date_range(start, pd.to_datetime('today').date())[1:]:
        if i.isocalendar()[2] in [6, 7]:
            continue
        logger.info('update stock warning: date %s' % i)
        update_stock_return3_warnings(i)
    return 'success'


def get_stock_return3_warnings(date):
    # 计算今日风险事件
    query = """select code, date, simple_return from stock_daily_quote where date >= (
    select min(d.d) from (select distinct date d from stock_daily_quote where date <= '{d}' 
    order by date desc limit 3) d) and date <= '{d}'""".format(d=date)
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


def update_stock_return3_warnings(date):
    # 计算今日风险事件
    return3_warnings, dates3 = get_stock_return3_warnings(date)
    # 取昨日风险事件，合并
    query = """select code, Start_Date, event, description from stock_warning
    where End_Date = '{end}' and event in (1, 2)""".format(end=dates3[1])
    warnings_yes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if warnings_yes.empty:
        return pd.DataFrame()
    warnings_today = warnings_yes.merge(return3_warnings, on='code', how='outer')
    # 更新事件，及对应日期
    warnings_today.loc[warnings_today['event_new'].isna(), 'End_Date'] = dates3[1]
    warnings_today.loc[warnings_today['event'].isna(), 'Start_Date'] = dates3[2]
    warnings_today.loc[~warnings_today['event_new'].isna(), 'event'] = warnings_today['event_new']
    warnings_today.loc[~warnings_today['simple_return'].isna(), 'description'] = warnings_today['simple_return']
    warnings_today['End_Date'] = warnings_today['End_Date'].fillna(dates3[2])
    warnings_today = warnings_today[['code', 'Start_Date', 'End_Date', 'event', 'description']]
    logger.info('number of stock warnings: %s' % (len(warnings_today)))
    DbHandleUtil.save('stock_warning', warnings_today)

if __name__ == '__main__':
    # pass
    df = save_warning_data(request_id=111, type=111)