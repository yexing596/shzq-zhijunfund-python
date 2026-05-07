#! usr/bin/env python3
# -*- coding:utf-8 -*-

import pdb
import datetime
import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20231114 SP6-投资者回报榜
# 更新频率： 年度更新，03-31之后的第2个工作日更新上一年12-31的数据
# 范围：四个权益类榜单（1-普通股票基金101010、2-偏股混合基金111010、3-灵活配置混合基金111020、4-指数型股票基金1020）

tn_output = 'SHZQ_BD_InvestorReturnST'
type_dict = {1: 101010, 2: 111010, 3: 111020, 4: 1020}
# type_dict = {4: 1020}  # debug


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    engine = DbUtil.get_engine('jywinnet')
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
    '''  # 升序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 检查运行日期是否满足要求
def check_date():
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')

    year = run_day.year
    month = run_day.month

    if month >= 4:
        report_date = str(year - 1) + '-12-31'
        d = str(year) + '-03-31'
    else:
        report_date = str(year - 2) + '-12-31'
        d = str(year - 1) + '-03-31'

    # 运行日期要求：每年3月31日之后的第2个工作日
    date_target = get_trading_day_nth(d, 2)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        # 当期数据为空的情况
        engine = DbUtil.get_engine('jywinnet')
        sql = f'''select count(*) as cnt from {tn_output} where EndDate='{report_date}'
            '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, report_date


# 获取资产净值
def get_asset(report_date, df_target, engine):
    report_date_start = str(int(report_date[:4]) - 3) + '-12-31'
    table_name = 'jydb.MF_MainFinancialIndexQ'
    sql = f'''select InnerCode, EndDate, NetAssetsValue
              from {table_name} 
              where EndDate >= '{report_date_start}' and EndDate <= '{report_date}' 
                    and right(left(EndDate, 10), 5) in ('03-31', '06-30', '09-30', '12-31')
                    and NetAssetsValue is not null
    '''
    df_nav = pd.read_sql(sql, engine)
    df_nav['EndDate'] = df_nav['EndDate'].astype(str).str[:10]
    df_nav = df_nav[df_nav['InnerCode'].isin(df_target['InnerCode'])]
    logger.info(f'df_nav: {len(df_nav)}')
    return df_nav


# 计算满足规模条件的基金: 近3年平均规模数据不小于2亿，且期间任一季度末资产净值不小于5000万
def filter_asset(df, df_nav):
    # df: InnerCode, EndDate, WANVProfitRate, TotalProfit, AVG_Asset
    ends = df['EndDate'].max()
    logger.info(f'ends: {ends}')

    # # 根据需求文档公式，平均规模=(近13个季度数据+T-1第四季度+T-2第四季度) / 15
    # for d in [str(int(ends[:4])-1)+'-12-31', str(int(ends[:4])-2)+'-12-31']:
    #     logger.info(f'copy_data: {d}')
    #     df = df.append(df[df['EndDate'] == d])

    s_mean = df.groupby('InnerCode')['AVG_Asset'].mean()
    df_mean = s_mean.reset_index()
    size = 2 * 10 ** 8  # 2亿
    s_asset = df_mean[df_mean['AVG_Asset'] >= size]['InnerCode']
    logger.info(f's_asset: {len(s_asset)}')
    # pdb.set_trace()

    # # 近12期季度末资产净值任意一期不小于5000万
    # d_t3 = str(int(ends[:4])-3)+'-12-31'
    # df_5k = df[df['EndDate'] > d_t3].groupby('InnerCode')['NetAssetsValue'].apply(lambda x: (x > 5 * 10 ** 7).all())
    # df_5k = df_5k.reset_index()
    # s_5k = df_5k[~df_5k['NetAssetsValue']]['InnerCode']  # 任意一期小于5000万

    # 期末资产净值不小于5000万
    # threshold = 5 * 10 ** 7
    threshold = size
    s_5k = df_nav[(df_nav['EndDate'] == ends) & (df_nav['NetAssetsValue'] < threshold)]['InnerCode']

    s_asset = set(s_asset).difference(set(s_5k))  # 剔除
    logger.info(f'[del_5k] s_asset: {len(s_asset)}')
    return s_asset


# 获取T年 非浮动费率型 的基金: 截止日期下 ChargeRateType=15000 ChargeRateDiv=170000000 且不存在ChargeRateType=21000的记录
def get_not_floating(report_date, engine):
    tn = 'jydb.MF_ChargeRateNew'
    sql = f'''select InnerCode, ChargeRateType
              from {tn}
              where ExcuteDate <= '{report_date}' and (CancelDate is null or CancelDate > '{report_date}')
                and (ChargeRateType=21000 or (ChargeRateType=15000 and ChargeRateDiv=170000000))
    '''
    df = pd.read_sql(sql, engine)
    fund_21000 = df[df['ChargeRateType'] == 21000]['InnerCode'].drop_duplicates()
    fund_code = df[~df['InnerCode'].isin(fund_21000)]['InnerCode'].drop_duplicates()
    logger.info(f'[{report_date}] not_floating: {len(fund_code)}')

    return fund_code


# 获取T年 无子代码的基金
def get_no_subcode(report_date, engine):
    tn = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, MainCode
              from {tn}
              where EstablishmentDate <= '{report_date}' 
    '''
    df = pd.read_sql(sql, engine)
    df = df.drop_duplicates()
    s_cnt = df.groupby('MainCode')['InnerCode'].count()
    s_cnt.name = 'cnt'
    df_cnt = s_cnt.to_frame()
    df = df.join(df_cnt, on='MainCode')
    fund_code = df[df['cnt'] == 1]['InnerCode'].drop_duplicates()
    logger.info(f'[{report_date}] no_subcode: {len(fund_code)}')
    return fund_code


# 获取T年管理费率
def get_manage_rate(report_date, engine):
    tn = 'jydb.MF_ChargeRateNew'
    sql = f'''select InnerCode, MinChargeRate/100 as MinChargeRate
              from {tn}
              where ExcuteDate <= '{report_date}' and (CancelDate is null or CancelDate > '{report_date}')
                and ChargeRateType=15000
    '''
    df = pd.read_sql(sql, engine)
    df = df.drop_duplicates()
    df['EndDate'] = report_date
    logger.info(f'[{report_date}] manage_rate: {len(df)}')
    return df


# 获取近3年管理费、管理费率
def get_manage_fee(report_date, engine):
    dt1 = str(int(report_date[:4]) - 1) + '-12-31'
    dt2 = str(int(report_date[:4]) - 2) + '-12-31'
    tn = 'jydb.MF_FundsReference'
    sql = f'''select InnerCode, EndDate, EndingBalance
              from {tn}
              where ProjectCode=204010 and EndDate in ('{report_date}', '{dt1}', '{dt2}')
    '''
    df = pd.read_sql(sql, engine)
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    df = df.drop_duplicates()
    logger.info(f'manage_fee: {len(df)}')

    df_r1 = get_manage_rate(report_date, engine)
    df_r2 = get_manage_rate(dt1, engine)
    df_r3 = get_manage_rate(dt2, engine)
    df_r = pd.concat([df_r1, df_r2, df_r3], ignore_index=True)
    logger.info(f'manage_rate: {len(df_r)}')

    # InnerCode, EndDate, EndingBalance, MinChargeRate
    df = df.join(df_r.set_index(['InnerCode', 'EndDate']), on=['InnerCode', 'EndDate'])
    return df


# 计算T年平均资产净值
def calc_avg_asset_t(row, df_nav, fee_dict, df_fee, df_etf_linked):
    # df_nav: InnerCode, EndDate, NetAssetsValue
    # df_fee: InnerCode, EndDate, EndingBalance, MinChargeRate
    code = row['InnerCode']
    end_dt = row['EndDate']
    start_dt = str(int(end_dt[:4]) - 1) + '-12-31'

    avg_asset = None
    # 如果是 无子代码且非浮动费率型基金，优先使用 T年管理费/T年管理费率 来计算T年平均规模
    if code in fee_dict[end_dt] and code not in df_etf_linked['InnerCode'].tolist():
        df_tmp = df_fee[(df_fee['InnerCode'] == code) & (df_fee['EndDate'] == end_dt)]
        if len(df_tmp) == 0:
            logger.warning(f'code: {code}')
            logger.warning(df_fee[(df_fee['InnerCode'] == code)])
        else:
            avg_asset = df_tmp.iloc[0]['EndingBalance'] / df_tmp.iloc[0]['MinChargeRate']

    if pd.isna(avg_asset) or avg_asset == 0:
        df_tmp = df_nav[(df_nav['InnerCode'] == code) & (df_nav['EndDate'] >= start_dt) & (df_nav['EndDate'] <= end_dt)]
        avg_asset = df_tmp['NetAssetsValue'].mean()
    return avg_asset


# 三年加权平均净值利润率=Π（1+WR*weight）-1
def calc_profit_rate(df):
    # df: EndDate, WANVProfitRate, TotalProfit, AVG_Asset
    df_tmp = df[['WANVProfitRate', 'AVG_Asset']]
    df_tmp['Weight'] = df_tmp['AVG_Asset'] / df_tmp['AVG_Asset'].mean()
    df_tmp['R'] = df_tmp['WANVProfitRate'] * df_tmp['Weight'] + 1
    r = df_tmp['R'].prod() - 1
    return r


def get_fee(report_date, report_date_t_1, report_date_t_2, engine):
    # 获取对应年度的 无子代码且非浮动利率的基金
    s1 = get_not_floating(report_date, engine)
    s1 = s1[s1.isin(get_no_subcode(report_date, engine))].tolist()
    logger.info(f's1: {len(s1)}')
    s2 = get_not_floating(report_date_t_1, engine)
    s2 = s2[s2.isin(get_no_subcode(report_date_t_1, engine))].tolist()
    logger.info(f's2: {len(s2)}')
    s3 = get_not_floating(report_date_t_2, engine)
    s3 = s3[s3.isin(get_no_subcode(report_date_t_2, engine))].tolist()
    logger.info(f's3: {len(s3)}')

    fee_dict = {report_date: s1, report_date_t_1: s2, report_date_t_2: s3}

    # 获取管理费、管理费率
    df_fee = get_manage_fee(report_date, engine)
    return fee_dict, df_fee


#
def get_change(engine, start_date, report_date):
    sql = f'''
        select DISTINCT A.InnerCode from 
        (select * from jydb.MF_MainFinancialIndex where BulletinType=5 
            and EndDate>='{start_date}' and EndDate<='{report_date}') A
        JOIN (select * from jydb.MF_MainFinancialIndex where BulletinType=5 
                and EndDate>='{start_date}' and EndDate<='{report_date}') B ON A.TransCode=B.TransCode
        WHERE A.InfoPublDate=B.InfoPublDate AND DATEDIFF(A.EndDate,B.EndDate)>0 AND DATEDIFF(A.EndDate,B.EndDate)<365            
    '''
    df = pd.read_sql(sql, engine)
    logger.info(f'df_change: {len(df)}')
    return df


def read_data(report_date, report_date_t_1, report_date_t_2, start_date, fee_dict, df_fee, engine, bd_type,
              fund_type, df_change):

    # 过滤基金类型
    tn_type_change = 'MFE_FundTypeChangeII'
    sql = f'''select InnerCode
              from {tn_type_change} 
              where (FundType={fund_type} or left(FundType, 4)={fund_type}) and 
                    StartDate <= '{start_date}' and (EndDate is null or EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    df_type = df_type.drop_duplicates()
    logger.info(f'df_type: {len(df_type)}')

    # 成立日期满足 小于等于统计区间起始日期
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, Type
              from {tn_fund} 
              where EstablishmentDate <= '{start_date}'
    '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')

    df_etf_linked = df_info[df_info['Type'] == 8]
    logger.info(f'df_etf_linked: {len(df_etf_linked)}')

    df_target = df_info[df_info['InnerCode'].isin(df_type['InnerCode'])][['InnerCode', 'SecuCode']]
    logger.info(f'df_target: {len(df_target)}')

    # pdb.set_trace()

    # BulletinType=5 年度报告
    table_name = 'jydb.MF_MainFinancialIndex'
    sql = f'''select InnerCode, EndDate, WANVProfitRate, TotalProfit
              from {table_name} 
              where EndDate in ('{report_date}', '{report_date_t_1}', '{report_date_t_2}') and BulletinType=5
    '''
    df = pd.read_sql(sql, engine)
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    df = df[df['InnerCode'].isin(df_target['InnerCode'])]
    logger.info(f'df: {len(df)}')

    # 获取规模数据
    df_nav = get_asset(report_date, df_target, engine)

    # 首先计算T年平均资产净值
    # InnerCode, EndDate, WANVProfitRate, TotalProfit, AVG_Asset
    df['AVG_Asset'] = df.apply(calc_avg_asset_t, args=(df_nav, fee_dict, df_fee, df_etf_linked), axis=1)
    # pdb.set_trace()
    # 满足规模条件的基金
    s_asset = filter_asset(df, df_nav)
    df_target = df_target[df_target['InnerCode'].isin(s_asset)]
    logger.info(f'[asset] df_target: {len(df_target)}')

    # pdb.set_trace()

    # 20231207 剔除区间内基金发生转型的基金（此处转型指的是年报中有两条分开的数据，而非上证分类转型）
    df_target = df_target[~df_target['InnerCode'].isin(df_change['InnerCode'])]
    logger.info(f'[del_change] df_target: {len(df_target)}')

    # pdb.set_trace()

    df_nav = df_nav[df_nav['InnerCode'].isin(df_target['InnerCode'])]
    logger.info(f'[target] df_nav: {len(df_nav)}')

    # 增加字段：基金利润 TotalProfit ------------------------------
    df_profit = df.groupby('InnerCode')['TotalProfit'].sum()
    # InnerCode, SecuCode, TotalProfit
    df_target = df_target.join(df_profit, on='InnerCode')

    # 增加字段：加权平均净值利润率 ---------------------------------
    s_profit_rate = df.groupby('InnerCode').apply(calc_profit_rate)
    s_profit_rate.name = 'WANVProfitRate'
    df_profit_rate = s_profit_rate.to_frame()
    # InnerCode, SecuCode, TotalProfit, WANVProfitRate
    df_target = df_target.join(df_profit_rate, on='InnerCode')

    # 增加字段：WANVProfitRateScore TotalProfitScore ------------------
    df_target['WANVProfitRateScore'] = df_target['WANVProfitRate'].rank(ascending=False)
    df_target['TotalProfitScore'] = df_target['TotalProfit'].rank(ascending=False)

    # 增加字段：CompositeScore CompositeRank ------------------
    df_target['CompositeScore'] = df_target['WANVProfitRateScore']*0.5 + df_target['TotalProfitScore']*0.5
    total_cnt = len(df_target)
    df_target['CompositeRank'] = df_target['CompositeScore'].rank(method='min')
    df_target['CompositeRank'] = df_target['CompositeRank'].apply(lambda x: str(int(x)) + '/' + str(total_cnt))

    df_target['EndDate'] = report_date
    df_target['BDType'] = bd_type
    df_target['Period'] = 1  # 近3年
    logger.info(f'df_target: {len(df_target)}')
    # logger.info(df_target.head())
    # pdb.set_trace()

    return df_target


def write_db(df):
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']
        bd_type = df.iloc[0]['BDType']
        sql_del = f'''delete from {tn_output} where EndDate='{report_date}' and BDType={bd_type} '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date} bd_type: {bd_type}')

        # 插入新数据
        df.to_sql(tn_output, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def bd_investor_return():
    logger.info(f'bd_investor_return -----------------------------------------')

    flag, run_day, report_date = check_date()
    logger.info(f'flag: {flag}  report_date: {report_date}  run_day: {run_day}')

    # flag, report_date = True, '2023-12-31'  # debug
    # logger.info(f'flag: {flag}  report_date: {report_date}')

    if flag:
        try:
            engine = DbUtil.get_engine('jywinnet')

            report_date_t_1 = str(int(report_date[:4]) - 1) + '-12-31'
            report_date_t_2 = str(int(report_date[:4]) - 2) + '-12-31'
            # 20231205 设立或转型后运作满39个月
            start_date = str(int(report_date[:4]) - 3) + '-10-01'
            # start_date = str(int(report_date[:4]) - 2) + '-01-01'

            logger.info(f'report_date_t_1: {report_date_t_1}')
            logger.info(f'report_date_t_2: {report_date_t_2}')
            logger.info(f'start_date: {start_date}')

            df_change = get_change(engine, start_date, report_date)
            fee_dict, df_fee = get_fee(report_date, report_date_t_1, report_date_t_2, engine)

            for bd_type, fund_type in type_dict.items():
                logger.info(f'{bd_type}: {fund_type} ------------------')
                df = read_data(report_date, report_date_t_1, report_date_t_2, start_date,
                               fee_dict, df_fee, engine, bd_type, fund_type, df_change)
                write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    bd_investor_return()
