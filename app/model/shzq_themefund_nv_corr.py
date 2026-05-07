#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on 20230727
@author: lsy
"""
import pandas as pd
import numpy as np
import datetime
import traceback
from app.utils import DbUtil
from app.common.log import logger
from shzq_themefund_corr4tech import cal_corr4single_q
import multiprocessing

pd.set_option('display.max_columns', 20)  # 设置显示最大列数
pd.set_option('display.max_rows', 200)  # 最大行数
pd.set_option('max_colwidth', 20)  # 列长度
pd.set_option('display.width', 200)  # 横向最多显示多少个字符

# 财联社板块指数-主题基金池（净值拟合版）
# 执行时间： 季度后第1个工作日早8点
# 基金范围： 同主题基金-标准主题的类型范围
# 主题指数范围： 财联社板块指数

# --------------------------------------------------------------------------------------
# mysql结果表
tn_corr = 'SHZQ_ThemeFund_NVCorr'       # 单期（含季度和近半年）


# 检查运行日期是否满足要求
def check_date(engine):
    flag = False
    run_day = datetime.date.today()
    run_day_str = run_day.strftime('%Y-%m-%d')

    # 季度截止日期
    quarter_date = pd.date_range(end=run_day, periods=1, freq='Q')
    quarter_date = str(quarter_date.tolist()[0])[:10]
    logger.info(f'quarter_date: {quarter_date}')

    # 运行日期要求：季度结束后的第1个工作日
    date_target = get_trading_day_nth(quarter_date, 1, engine)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        # 或者第1个工作日后，当期数据为空的情况
        sql = f'''select count(*) as cnt from {tn_corr} where EndDate='{quarter_date}'
            '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, quarter_date


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n, engine):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序，取最后一个日期

    df = pd.read_sql(sql, engine)
    result = df['TradingDate'].tolist()[-1]
    result = result.strftime('%Y-%m-%d')
    return result


# 获取最近N个报告期日期
def get_lastest_report_date(type, end_date, n):
    result = None
    if type == 1:  # 季报
        result = [end_date]
        report_dict = {'-03-31': '-12-31', '-06-30': '-03-31', '-09-30': '-06-30', '-12-31': '-09-30'}
        for i in range(n-1):
            last_date = result[-1]
            end_year = int(last_date[:4])
            end_m_d = last_date[4:]
            if end_m_d == '-03-31':
                end_year = end_year-1
            result.append(str(end_year) + report_dict.get(end_m_d))

    elif type == 2:  # 年报/半年报
        report_dict = {'-12-31': '-06-30', '-06-30': '-12-31'}
        if end_date.endswith('-06-30') or end_date.endswith('-12-31'):
            result = [end_date]
        elif end_date.endswith('-03-31'):
            result = [str(int(end_date[:4])-1) + '-12-31']
        else:  # if end_date.endswith('-09-30')
            result = [end_date[:4] + '-06-30']

        for i in range(n-1):
            last_date = result[-1]
            end_year = int(last_date[:4])
            end_m_d = last_date[4:]
            if end_m_d == '-06-30':
                end_year = end_year-1
            result.append(str(end_year) + report_dict.get(end_m_d))

    return result


# 获取季度和近半年的开始日期
def get_firstday(quarter_date):
    end = datetime.datetime.strptime(quarter_date, '%Y-%m-%d')
    year = end.year
    month = end.month
    mp = {3: '-01-01', 6: '-04-01', 9: '-07-01', 12: '-10-01'}
    mp_6m = {3: '-10-01', 6: '-01-01', 9: '-04-01', 12: '-07-01'}

    firstday_quarter = str(year) + mp.get(month)  # 当年
    if month == 3:
        firstday_6m = str(year - 1) + mp_6m.get(month)
    else:
        firstday_6m = str(year) + mp_6m.get(month)

    return firstday_quarter, firstday_6m


# 适用范围
def get_fund_target(end_date, engine):

    # jywinnet
    tn_fund_typechange = 'MFE_FundTypeChangeNew'
    tn_fund_type = 'MFE_FundType'

    # jydb
    tn_fund_info = 'jydb.MF_FundArchives'
    tn_secu = 'jydb.SecuMain'

    # zhijunfund
    tn_assetallocation = 'zhijunfund.fund_assetallocation'

    # 基金范围筛选
    active_type = [101010, 111010, 111020]  # 普通股票、偏股混合、灵活配置混合
    passive_type = [102010, 102020, 112010, 112020]  # 标准指数股票、增强指数股票、标准指数混合、增强指数混合
    type_all = active_type + passive_type
    fund_type_str = ",".join([str(c) for c in type_all])

    # 查询基金分类
    sql = f'''select distinct a.InnerCode, c.SecuCode, c.SecuAbbr, a.FundType, b.FundTypeName
              from {tn_fund_typechange} a
              left join {tn_fund_type} b on a.FundType=b.FundTypeCode
              left join {tn_secu} c on c.InnerCode=a.InnerCode
              where a.StartDate <= '{end_date}' and (a.EndDate is null or a.EndDate > '{end_date}')
                    and FundType in ({fund_type_str})
                    and c.SecuCode is not null
    '''
    df_fund_target = pd.read_sql(sql, engine)
    logger.info(f'df_fund_target: {len(df_fund_target)}')

    # 处理 灵活配置混合基金
    df_fund_target = process_lhpzhh(df_fund_target, end_date, tn_assetallocation, engine)
    logger.info(f'[process_lhpzhh] df_fund_target: {len(df_fund_target)}')

    # 获取转型前后代码的映射关系
    sql = f'''select distinct InnerCode, EstablishmentDate, TransCode 
              from {tn_fund_info} 
              where EstablishmentDate < '{end_date}'
        '''
    df_trans = pd.read_sql(sql, engine)
    logger.info(f'df_trans: {len(df_trans)}')

    def get_lst(df_input):
        return df_input.sort_values(by='EstablishmentDate', ascending=False)['InnerCode'].to_list()

    s = df_trans.groupby('TransCode').apply(get_lst)  # mapping
    code_lst = [i for i in s.values if len(i) > 1]
    code_mapping = dict()
    for code in df_fund_target['InnerCode']:
        for i in code_lst:
            if code in i:
                for j in i[i.index(code) + 1:]:
                    code_mapping[j] = code
    logger.info(f'code_mapping: {len(code_mapping)}')

    # 添加 成立日期字段
    sql = f'''select InnerCode, EstablishmentDate, EstablishmentDateII
              from {tn_fund_info} 
              where EstablishmentDate is not null
    '''
    df_start = pd.read_sql(sql, engine)
    logger.info(f'df_start: {len(df_start)}')
    df_start['EstablishDate'] = np.where(pd.isna(df_start['EstablishmentDateII']),
                                         df_start['EstablishmentDate'], df_start['EstablishmentDateII'])
    df_start = df_start[['InnerCode', 'EstablishDate']]

    df_fund_target = df_fund_target.join(df_start.set_index('InnerCode'), on='InnerCode')

    return df_fund_target, code_mapping


# 灵活配置混合基金 股票仓位需满足：近4个报告期都>=50% and 至少3个报告期>=60%
def process_lhpzhh(df_fund_target, end_date, tn_assetallocation, engine):
    # InnerCode, SecuCode, SecuAbbr, EstablishDate, FundType, FundTypeName
    df_tmp = df_fund_target[df_fund_target['FundType'] == 111020]
    if len(df_tmp) == 0:
        return df_fund_target

    lhpz_code = df_tmp['SecuCode'].drop_duplicates()
    logger.info(f'lhpz_code: {len(lhpz_code)}')
    code_sql_str = str(tuple(lhpz_code)).replace(',)', ')')
    date_lst = get_lastest_report_date(1, end_date, 4)
    date_sql_str = str(tuple(date_lst)).replace(',)', ')')
    sql = f'''
            select SecuCode, ratio_nv
            From {tn_assetallocation}
            where SecuCode in {code_sql_str} and report_date in {date_sql_str} and asset_type_code=10020
    '''
    df_asset = pd.read_sql(sql, engine)
    logger.info(f'df_asset: {len(df_asset)}')

    df_tmp = df_asset.groupby('SecuCode').count().reset_index()
    df_tmp = df_tmp.rename(columns={'ratio_nv': 'Cnt'})
    df_tmp = df_asset.join(df_tmp.set_index('SecuCode'), on='SecuCode')
    df_tmp = df_tmp[df_tmp['Cnt'] == 4]
    logger.info(f'[cnt=4] df_tmp: {len(df_tmp)}')

    df_tmp = df_tmp.drop('Cnt', axis=1)
    df_tmp_1 = df_tmp.groupby('SecuCode').apply(lambda x: 1 if (x['ratio_nv'] >= 0.5).all() else 0)
    df_tmp_1 = df_tmp_1[df_tmp_1 == 1]
    df_tmp = df_tmp[df_tmp['SecuCode'].isin(df_tmp_1.index)]  # 满足都大于等于50%
    logger.info(f'[>=50%] df_tmp: {len(df_tmp)}')

    df_tmp = df_tmp[df_tmp['ratio_nv'] >= 0.6]
    df_tmp = df_tmp.groupby('SecuCode').count()
    df_tmp = df_tmp[df_tmp >= 3]  # 满足3个报告期>=60%
    logger.info(f'[target] lhpz_code: {len(df_tmp)}')

    not_target = set(lhpz_code) - set(df_tmp.index)  # 不满足条件的
    logger.info(f'[not_target] lhpz_code: {len(not_target)}')
    df_fund_target = df_fund_target[~df_fund_target['SecuCode'].isin(not_target)]
    return df_fund_target


# 处理转型映射，获取目标数据
def process_trans(df_dret_fund, df_fund_target, code_mapping):
    # 目标+转型前
    code_lst = df_fund_target['InnerCode'].tolist()
    logger.info(f'code_lst: {len(code_lst)}')
    code_lst.extend(code_mapping.keys())
    logger.info(f'[add_trans] code_lst: {len(code_lst)}')

    df_dret_fund = df_dret_fund[df_dret_fund['InnerCode'].isin(code_lst)]
    df_dret_fund = df_dret_fund.replace({'InnerCode': code_mapping})

    return df_dret_fund


# 读取日收益率数据： 基金、财联社板块指数、沪深300指数
def read_data(end_date, firstday_6m, engine, s_platecode):

    # jywinnet
    tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'  # 主题基金基础表
    tn_plate = 'SHZQ_ThemeFund_Cls_PlateQuote'

    # jydb
    tn_return_fund = 'MF_FundNetValueRe'
    tn_hs = 'QT_IndexQuote'

    # 读取目标基金、转型前后代码映射关系
    # InnerCode, SecuCode, SecuAbbr, EstablishDate, FundType, FundTypeName
    df_fund_target, code_mapping = get_fund_target(end_date, engine)

    sql = f'''select InnerCode, TradingDay as EndDate, NVRDailyGrowthRate/100 as DailyGrowthRate
              from jydb.{tn_return_fund}
              where TradingDay<='{end_date}' and TradingDay>='{firstday_6m}'
    '''
    df_dret_fund = pd.read_sql(sql, engine)
    logger.info(f'df_dret_fund: {len(df_dret_fund)}')

    df_dret_fund = process_trans(df_dret_fund, df_fund_target, code_mapping)
    logger.info(f'[target] df_dret_fund: {len(df_dret_fund)}')

    # 读取财联社板块的日收益率
    if s_platecode is None:
        sql = f'''select b.ThemeID, a.Date as EndDate, a.ChangePx as DailyGrowthRate
                  from {tn_plate} a
                  left join {tn_basic_info} b on b.PlateCode = a.PlateCode
                  where a.Date<='{end_date}' and a.Date>='{firstday_6m}'
        '''
    else:
        code_lst = str(tuple(s_platecode)).replace(',)', ')')
        sql = f'''select b.ThemeID, a.Date as EndDate, a.ChangePx as DailyGrowthRate
                  from {tn_plate} a
                  left join {tn_basic_info} b on b.PlateCode = a.PlateCode
                  where a.PlateCode in {code_lst} and a.Date<='{end_date}' and a.Date>='{firstday_6m}'
        '''
    df_dret_plate = pd.read_sql(sql, engine)
    df_dret_plate['EndDate'] = df_dret_plate['EndDate'].astype('datetime64[ns]')
    logger.info(f'df_dret_plate: {len(df_dret_plate)}')

    # 读取沪深300指数的日收益率
    sql = f'''select TradingDay as EndDate, ChangePCT/100 as DailyGrowthRate
              from {tn_hs}
              where InnerCode=3145 and TradingDay<='{end_date}' and TradingDay>='{firstday_6m}'
    '''
    df_dret_hs = pd.read_sql(sql, engine)
    logger.info(f'df_dret_hs: {len(df_dret_hs)}')

    return df_dret_fund, df_dret_plate, df_dret_hs, df_fund_target


def calc_detail(args):
    fund_lst, mf_dret, pq_dret, hs_dret_sq, firstday_quarter = args

    df = pd.DataFrame()

    theme_lst = pq_dret['ThemeID'].drop_duplicates().tolist()
    theme_num = len(theme_lst)
    fund_num = len(fund_lst)
    logger.info(f'theme_lst: {theme_num}  fund_lst: {fund_num}')

    # 循环每个基金和主题
    fund_cnt = 0
    for fund in fund_lst:
        fund_cnt += 1
        if fund_cnt % 10 == 0:
            logger.info(f'processing: {fund_cnt}/{fund_num}')

        # theme_cnt = 0
        for theme in theme_lst:
            # theme_cnt += 1
            # logger.info(f'processing: {theme_cnt}/{theme_num}')

            mf_dret_sq = mf_dret[mf_dret['InnerCode'] == fund]
            pq_dret_sq = pq_dret[pq_dret['ThemeID'] == theme]

            # 计算近半年值
            corr_6m, pcorr_6m = cal_corr4single_q(mf_dret_sq, pq_dret_sq, hs_dret_sq, False, 0.7)  # 半年

            # 计算季度值
            mf_dret_sq = mf_dret_sq[mf_dret_sq['tra_date'] >= firstday_quarter]
            pq_dret_sq = pq_dret_sq[pq_dret_sq['tra_date'] >= firstday_quarter]
            corr, pcorr = cal_corr4single_q(mf_dret_sq, pq_dret_sq, hs_dret_sq, True, 0.7)  # 季度

            d = {'ThemeID': theme, 'InnerCode': fund, 'Correlation': corr, 'PCorrelation': pcorr,
                 'Correlation6M': corr_6m, 'PCorrelation6M': pcorr_6m}
            df = df.append(d, ignore_index=True)

    logger.info(f'df: {len(df)}')
    return df


# 计算相关系数
def compute(df_dret_fund, df_dret_plate, df_dret_hs, firstday_quarter, df_fund_target):

    # 映射算法字段
    mf_dret = df_dret_fund.rename(columns={'EndDate': 'tra_date', 'DailyGrowthRate': 'd_ret'})
    pq_dret = df_dret_plate.rename(columns={'EndDate': 'tra_date', 'DailyGrowthRate': 'd_ret'})
    hs_dret_sq = df_dret_hs.rename(columns={'EndDate': 'tra_date', 'DailyGrowthRate': 'i_ret'})

    fund_all_lst = mf_dret['InnerCode'].drop_duplicates().tolist()
    fund_num = len(fund_all_lst)
    logger.info(f'fund_lst: {fund_num}')

    # 计算-多进程
    parallel_cnt = 4
    pool = multiprocessing.Pool(parallel_cnt)
    fund_lst_lst = np.array_split(fund_all_lst, parallel_cnt)
    args = zip(fund_lst_lst, [mf_dret] * parallel_cnt, [pq_dret] * parallel_cnt, [hs_dret_sq] * parallel_cnt, [firstday_quarter] * parallel_cnt)
    result_lst = pool.map(calc_detail, args)

    pool.close()
    pool.join()

    df_result = pd.DataFrame()
    for i in result_lst:
        df_result = df_result.append(i)
    df_result = df_result.reset_index(drop=True)

    # 组合字段 FundType, FundTypeName
    df_result = df_result.join(df_fund_target.set_index('InnerCode'), on='InnerCode')
    df_result = df_result.rename(columns={'FundType': 'FundTypeCode', 'FundTypeName': 'FundType'})

    return df_result


def write_db(df, table_name):
    logger.info(f'[{table_name}] start write_db -----------')
    engine = DbUtil.get_engine('jywinnet')

    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


# s_platecode 参数仅对每日增量板块有效
def main(engine, quarter_date, s_platecode=None):
    logger.info(f'theme_nv_corr -------------------------')
    firstday_quarter, firstday_6m = get_firstday(quarter_date)
    logger.info(f'firstday_quarter: {firstday_quarter}  firstday_6m: {firstday_6m}')

    # 读取日收益率
    df_dret_fund, df_dret_plate, df_dret_hs, df_fund_target = read_data(quarter_date, firstday_6m, engine, s_platecode)

    # 计算
    df = compute(df_dret_fund, df_dret_plate, df_dret_hs, firstday_quarter, df_fund_target)

    df['EndDate'] = quarter_date
    logger.info(f'df: {len(df)}')
    logger.info(df.sample(5))

    # 入库
    write_db(df, tn_corr)


# 主方法
def theme_nv_corr():

    # 数据库连接
    engine = DbUtil.get_engine('jywinnet')

    flag, run_day, quarter_date = check_date(engine)
    logger.info(f'flag: {flag}  run_day: {run_day}')

    # flag = True  # debug
    # quarter_date = '2023-04-30'

    if flag:
        try:
            main(engine, quarter_date)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


def run_history():  # 近3年
    date_lst = [
        '2020-09-30', '2020-12-31',
        '2021-03-31', '2021-06-30', '2021-09-30', '2021-12-31',
        '2022-03-31', '2022-06-30', '2022-09-30', '2022-12-31',
        '2023-03-31', '2023-06-30'
    ]
    for quarter_date in date_lst:
        try:
            engine = DbUtil.get_engine('jywinnet')
            main(engine, quarter_date)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    theme_nv_corr()
