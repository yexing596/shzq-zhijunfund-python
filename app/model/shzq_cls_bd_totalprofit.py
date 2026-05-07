#! usr/bin/env python3
# -*- coding:utf-8 -*-

import datetime
import traceback
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil


# 20230519 基金榜单-公募基金评价榜-基金利润
# 20231016 SP6需求 增加14个字段、样本剔除FOF(15)/货币市场基金(13)/其他基金(17)、区间内发生类型变更则不统计指标/不参与排名
# 更新频率： 季度更新，季度结束后的第17个工作日更新 定时任务crontab： 0 23 * 1,2,4,5,7,8,10,11 *
# 范围：剔除FOF(15)/货币市场基金(13)/其他基金(17)

tn_type = 'MFE_FundTypeII'
tn_type_change = 'MFE_FundTypeChangeII'


# 获取交易日：start之后的第n个交易日
def get_trading_day_nth(start, n):
    sql = f'''select TradingDate 
              from jydb.QT_TradingDayNew 
              where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
              order by TradingDate limit {n}
            '''  # 升序，取最后一个日期
    engine = DbUtil.get_engine('jywinnet')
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

    if month < 3:
        report_date = str(year-1) + '-12-31'
    elif month < 6:
        report_date = str(year) + '-03-31'
    elif month < 9:
        report_date = str(year) + '-06-30'
    else:
        report_date = str(year) + '-09-30'

    # 运行日期要求：季度结束后的第17个工作日
    date_target = get_trading_day_nth(report_date, 17)  # %Y-%m-%d
    logger.info(f'date_target: {date_target}')

    if run_day_str == date_target:
        flag = True
    elif run_day_str > date_target:
        engine = DbUtil.get_engine('jywinnet')
        # 当期数据为空的情况
        table_name = 'SHZQ_CLS_BD_TotalProfit'
        sql = f'''select count(*) as cnt from {table_name} where EndDate='{report_date}'
        '''
        df = pd.read_sql(sql, engine)
        cnt = df.iloc[0]['cnt']
        if cnt == 0:
            flag = True

    return flag, run_day_str, report_date


# 20231016 获取基金分类变更数据
def get_fund_type_change(engine):
    sql = f'''select distinct InnerCode, EndDate
              from {tn_type_change} 
              where EndDate is not null
    '''
    df = pd.read_sql(sql, engine)
    df['EndDate'] = df['EndDate'].astype(str).str[:10]
    logger.info(df.head(3))
    return df


# 获取在区间范围内发生类型变更的基金
def get_fund_changed(df_change, start, end):
    s_fund_changed = df_change[(df_change['EndDate'] > start) & (df_change['EndDate'] <= end)]['InnerCode'].drop_duplicates()
    return s_fund_changed


# 20231027 获取主代码基金
def get_main_fund(engine):
    tn_fund = 'jydb.MF_FundArchives'
    sql = f'''select InnerCode, SecuCode, MainCode, EstablishmentDate
              from {tn_fund} 
    '''
    df_fund_target = pd.read_sql(sql, engine)
    df_fund_target = df_fund_target.drop_duplicates()
    logger.info(f'df_fund_target: {len(df_fund_target)}')

    # df_fund_target: InnerCode, EstablishmentDate, SecuCode, MainCode

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df_fund_target[df_fund_target['SecuCode'] == df_fund_target['MainCode']]
    logger.info(f'main_fund_1: {len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df_fund_target[~df_fund_target['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name = 'EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    logger.info(f'main_fund_2: {len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    logger.info(f'main_fund: {len(s)}')
    return s, df_fund_target


def get_main_mapping(s, df):
    main_lst = s.tolist()
    df = df[~df['EstablishmentDate'].isnull()]
    df = df[['InnerCode', 'MainCode']].drop_duplicates()
    logger.info(f'[get_main_mapping] df: {len(df)}')

    df_tmp = df.groupby('MainCode')['InnerCode'].apply(lambda x: x.tolist()).reset_index()
    df_tmp['Main'] = df_tmp['InnerCode'].apply(lambda x: [i for i in x if i in main_lst])
    df_tmp['MainCnt'] = df_tmp['Main'].apply(lambda x: len(x))
    max_main_cnt = df_tmp["MainCnt"].max()
    logger.info(f'main_cnt max should be 1: {max_main_cnt}')
    if max_main_cnt > 1:
        logger.info(df_tmp[df_tmp['MainCnt'] > 1].sample(2))

    main_map = {}          # 主代码：[非主代码]
    main_map_inverse = {}  # 非主代码： 主代码

    def get_map(s):
        m = s['Main']
        a = s['InnerCode']
        if len(m) > 0:
            a.pop(a.index(m[0]))
            main_map[m[0]] = a
            for i in a:
                main_map_inverse[i] = m[0]

    df_tmp.apply(get_map, axis=1)

    logger.info(f'main_map: {len(main_map)}')
    logger.info(f'main_map_inverse: {len(main_map_inverse)}')

    return main_map, main_map_inverse


# 获取最近N个报告期日期
def get_lastest_report_date(end_date, n):
    result = [end_date]
    report_dict = {'-03-31': '-12-31', '-06-30': '-03-31', '-09-30': '-06-30', '-12-31': '-09-30'}
    for i in range(n-1):
        last_date = result[-1]
        end_year = int(last_date[:4])
        end_m_d = last_date[4:]
        if end_m_d == '-03-31':
            end_year = end_year-1
        result.append(str(end_year) + report_dict.get(end_m_d))

    return result


# 获取近十年区间的开始日期
def get_firstday_period_dict(end_date):
    end = datetime.datetime.strptime(end_date, '%Y-%m-%d')
    end_next = end + datetime.timedelta(days=1)
    year = end_next.year
    month_day = end_next.strftime('%Y-%m-%d')[4:]

    firstday_dict = dict()

    # 20231016：近半年
    month = end_next.month
    day = month_day[-3:]
    month_dict = {7: '-01', 10: '-04', 1: '-07', 4: '-10'}
    if month > 6:
        firstday_dict[0.5] = str(year) + month_dict.get(month) + day
    else:
        firstday_dict[0.5] = str(year - 1) + month_dict.get(month) + day

    # 近1~10年
    for i in range(10):
        j = i + 1
        firstday_dict[j] = str(year - j) + month_day

    return firstday_dict


# 处理T-1、T-2、T-3年数据
def process_t(df, df_info, df_type_change, report_date_t, n, engine):
    logger.info(f'process t-{n} -----------')
    profit_name = f'TotalProfitYM{n}'
    rank_name = f'RankYM{n}'

    df_t = df[df['EndDate'].str.startswith(report_date_t[:4])]
    logger.info(f'df_t: {len(df_t)}')
    df_t = df_t[pd.isna(df_t['ExpireDate']) | (df_t['ExpireDate'] > report_date_t)]
    logger.info(f'[del_expire] df_t: {len(df_t)}')

    s = df_t.groupby('InnerCode')['TotalProfit'].sum()
    s.name = profit_name
    df_t = s.to_frame().reset_index()
    logger.info(f'df_t: {len(df_t)}')

    # 合并基金类型
    sql = f'''select InnerCode, FundType as FundTypeCode
              from {tn_type_change}
              where StartDate <= '{report_date_t}' and (EndDate is null or EndDate > '{report_date_t}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'[T-{n}] df_type: {len(df_type)}')

    df_t = df_t.join(df_type.set_index('InnerCode'), on='InnerCode')
    df_t = df_t.join(df_info[['InnerCode', 'EstablishDate']].set_index('InnerCode'), on='InnerCode')
    # T-N 排名
    year_start = report_date_t[:4] + '-01-01'
    df_tmp = df_t[df_t['EstablishDate'] <= year_start][['InnerCode', 'FundTypeCode', profit_name]]

    # 20231016 排名区间内基金类型发生变更，则不统计指标值，不参与排名
    s_fund_changed = get_fund_changed(df_type_change, year_start, report_date_t)
    logger.info(f's_fund_changed: {len(s_fund_changed)}')
    df_tmp = df_tmp[~df_tmp['InnerCode'].isin(s_fund_changed)]

    df_tmp = calc_rank(df_tmp, profit_name, rank_name)
    return df_tmp


def read_data(report_date):
    t_1_year = str(int(report_date[:4]) - 1)
    t_2_year = str(int(report_date[:4]) - 2)
    t_3_year = str(int(report_date[:4]) - 3)
    report_date_t_1 = t_1_year + '-12-31'
    report_date_t_2 = t_2_year + '-12-31'
    report_date_t_3 = t_3_year + '-12-31'
    logger.info(f'report_date_t_1: {report_date_t_1}')
    logger.info(f'report_date_t_2: {report_date_t_2}')
    logger.info(f'report_date_t_3: {report_date_t_3}')

    firstday_period_dict = get_firstday_period_dict(report_date)
    logger.info(f'firstday_period_dict: {firstday_period_dict}')

    engine = DbUtil.get_engine('jywinnet')

    df_type_change = get_fund_type_change(engine)
    logger.info(f'df_type_change: {len(df_type_change)}')

    table_name = 'jydb.MF_MainFinancialIndexQ'
    sql = f'''select InnerCode, EndDate, TotalProfit
                from {table_name} 
                where EndDate >= '{firstday_period_dict.get(10)}' and EndDate <= '{report_date}' 
                    and InfoSource in (17,61,23,63) and TotalProfit is not null
    '''
    df_all = pd.read_sql(sql, engine)
    df_all['EndDate'] = df_all['EndDate'].astype(str).str[:10]
    # logger.info(f'df_all: {df_all.head()}')
    logger.info(f'df_all: {len(df_all)}')

    # 20231027 基金利润合并值：合并多代码为主代码
    s_main, df_fund_target = get_main_fund(engine)
    _, main_map_inverse = get_main_mapping(s_main, df_fund_target)
    df_all = df_all.replace({'InnerCode': main_map_inverse})
    df_all = df_all.groupby(['InnerCode', 'EndDate'])['TotalProfit'].sum().reset_index()
    logger.info(f'[main] df_all: {len(df_all)}')

    # 合并基础信息
    tn_fund = 'jydb.MF_FundArchives'
    tn_advisor = 'jydb.MF_InvestAdvisorOutline'
    sql = f'''select a.InnerCode, a.SecuCode, a.MainCode, a.EstablishmentDate as EstablishDate, a.ExpireDate,
                b.InvestAdvisorAbbrName
              from {tn_fund} a 
              left join {tn_advisor} b on b.InvestAdvisorCode=a.InvestAdvisorCode
    '''
    df_info = pd.read_sql(sql, engine)
    logger.info(f'df_info: {len(df_info)}')

    # 20231101 基金经理 取数逻辑修改
    tn_manager = 'jydb.MF_FundManagerNew'
    sql = f'''select InnerCode, Name as Manager from {tn_manager} 
              where PostName=1 and AccessionDate <= '{report_date}' and (DimissionDate is null or DimissionDate > '{report_date}')
          '''
    df_manager = pd.read_sql(sql, engine)
    logger.info(f'df_manager: {len(df_manager)}')

    df_manager = df_manager.groupby('InnerCode').apply(lambda x: ','.join(x['Manager']))
    df_manager.name = 'Manager'
    df_manager = df_manager.to_frame()
    logger.info(f'[str_join] df_manager: {len(df_manager)}')

    df_info = df_info.join(df_manager, on='InnerCode')

    df_all = df_all.join(df_info[['InnerCode', 'ExpireDate', 'EstablishDate']].set_index('InnerCode'), on='InnerCode')
    df_all = df_all[pd.isna(df_all['ExpireDate']) | (df_all['ExpireDate'] > report_date)]
    logger.info(f'[del_expire] df_all: {len(df_all)}')

    # 20231027：仅保留“主代码成立大于6个月，且有披露近2个季度基金利润数据的基金”
    df_all = df_all[df_all['EstablishDate'] <= firstday_period_dict.get(0.5)]
    logger.info(f'[del_new] df_all: {len(df_all)}')
    logger.info(f'[fund_cnt] df_all: {df_all["InnerCode"].drop_duplicates().count()}')

    # date_top2 = df_all['EndDate'].drop_duplicates().sort_values(ascending=False).head(2)
    date_top2 = get_lastest_report_date(report_date, 2)
    logger.info(f'date_top2: {date_top2}')

    df_tmp = df_all[df_all['EndDate'].isin(date_top2)].groupby('InnerCode')['EndDate'].count()
    logger.info(set(df_all["InnerCode"].drop_duplicates()) - set(df_tmp.index.values))
    df_tmp = df_tmp[df_tmp == 2]
    logger.info(len(df_tmp))

    df_all = df_all[df_all['InnerCode'].isin(df_tmp.index.values)]
    logger.info(f'[has_top2] df_all: {len(df_all)}')

    start = t_3_year + '-01-01'
    df = df_all[df_all['EndDate'] >= start]
    logger.info(f'df: {len(df)}')

    # 当年的数据
    df_target = df[df['EndDate'].str.startswith(report_date[:4])]
    logger.info(f'df_target: {len(df_target)}')
    assert report_date == df_target['EndDate'].max()
    logger.info(df_target.head())

    s = df_target.groupby('InnerCode')['TotalProfit'].sum()
    s.name = 'TotalProfitYTD'
    df_target = s.to_frame().reset_index()
    df_target['EndDate'] = report_date
    logger.info(f'df_target: {len(df_target)}')

    df_target = df_target.join(df_info.set_index('InnerCode'), on='InnerCode')

    # df_target = df_target[df_target['EstablishDate'] <= report_date[:4] + '-01-01']

    # 合并基金名称 SecuAbbr
    tn_abbr = 'jydb.SecuMain'
    fund_lst = ','.join(df_target['InnerCode'].astype('str'))
    sql = f'''select InnerCode, SecuAbbr from {tn_abbr} where InnerCode in ({fund_lst})'''
    df_abbr = pd.read_sql(sql, engine)
    logger.info(f'df_abbr: {len(df_abbr)}')

    df_target = df_target.join(df_abbr.set_index('InnerCode'), on='InnerCode')

    # 合并基金类型
    sql = f'''select a.InnerCode, a.FundType as FundTypeCode, b.FundTypeName as FundType,
                     c.FundTypeName as FundTypeLevel2, d.FundTypeName as FundTypeLevel1
              from {tn_type_change} a
              left join {tn_type} b on b.FundTypeCode=a.FundType
              left join {tn_type} c on c.FundTypeCode=b.FNodeCode
              left join {tn_type} d on d.FundTypeCode=c.FNodeCode
              where a.StartDate <= '{report_date}' and (a.EndDate is null or a.EndDate > '{report_date}')
    '''
    df_type = pd.read_sql(sql, engine)
    logger.info(f'df_type: {len(df_type)}')

    df_target = df_target.join(df_type.set_index('InnerCode'), on='InnerCode')
    df_target = df_target[~df_target['FundTypeLevel1'].isin(['FOF', '货币市场基金', '其他基金'])]  # 剔除
    df_target = df_target[df_target['FundTypeCode'] != 145010]  # 剔除 其他QDII基金
    logger.info(f'[del_type] df_target: {len(df_target)}')

    # 20230524 运作满整年的才参与当年的排名
    # 排名 RankYTD
    if report_date.endswith('12-31'):
        year_start = report_date[:4] + '-01-01'
        df_tmp = df_target[df_target['EstablishDate'] <= year_start][['InnerCode', 'FundTypeCode', 'TotalProfitYTD']]

        # 20231016 排名区间内基金类型发生变更，则不统计指标值，不参与排名
        s_fund_changed = get_fund_changed(df_type_change, year_start, report_date)
        logger.info(f's_fund_changed: {len(s_fund_changed)}')
        df_tmp = df_tmp[~df_tmp['InnerCode'].isin(s_fund_changed)]

        df_tmp['rank'] = df_tmp.groupby('FundTypeCode')['TotalProfitYTD'].rank(ascending=False, method='min')
        s = df_tmp.groupby('FundTypeCode')['TotalProfitYTD'].count()
        s.name = 'cnt'
        df_cnt = s.to_frame()
        df_tmp = df_tmp.join(df_cnt, on='FundTypeCode')
        df_tmp['rank'] = df_tmp.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
        df_tmp = df_tmp.rename(columns={'rank': 'RankYTD'})
        df_target = df_target.join(df_tmp[['InnerCode', 'RankYTD']].set_index('InnerCode'), on='InnerCode')
        # 不统计指标值
        df_target['TotalProfitYTD'] = df_target.apply(lambda x: None if x['InnerCode'] in s_fund_changed.values else x['TotalProfitYTD'], axis=1)
        # 对于单一类型下参与排名的样本不超过10的，不进行排名
        df_target['RankYTD'] = df_target['RankYTD'].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)

    # T-1年数据 -----------------------------------------------
    df_tmp = process_t(df, df_info, df_type_change, report_date_t_1, 1, engine)
    df_target = df_target.join(df_tmp[['InnerCode', 'TotalProfitYM1', 'RankYM1']].set_index('InnerCode'), on='InnerCode')

    # T-2年数据 -----------------------------------------------
    df_tmp = process_t(df, df_info, df_type_change, report_date_t_2, 2, engine)
    df_target = df_target.join(df_tmp[['InnerCode', 'TotalProfitYM2', 'RankYM2']].set_index('InnerCode'), on='InnerCode')

    # T-2年数据 -----------------------------------------------
    df_tmp = process_t(df, df_info, df_type_change, report_date_t_3, 3, engine)
    df_target = df_target.join(df_tmp[['InnerCode', 'TotalProfitYM3', 'RankYM3']].set_index('InnerCode'), on='InnerCode')

    # 20230825 增加字段 近[1,3,5,7,10]年基金利润及同类排名
    # 20231016 增加字段 近[0.5,2,4,6,8,9]年基金利润及同类排名
    df_type = df_type[['InnerCode', 'FundTypeCode']]
    for i in [0.5, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]:
        if i == 0.5:
            profit_name = 'TotalProfit6M'
            rank_name = 'Rank6M'
        else:
            profit_name = f'TotalProfit{i}Y'
            rank_name = f'Rank{i}Y'

        firstday = firstday_period_dict.get(i)
        df_period = df_all[df_all['EndDate'] >= firstday]
        df_period = df_period[pd.isna(df_period['ExpireDate']) | (df_period['ExpireDate'] > report_date)]
        df_period = df_period[df_period['EstablishDate'] <= firstday]
        logger.info(f'[period={i}] df_period: {len(df_period)}')

        s = df_period.groupby('InnerCode')['TotalProfit'].sum()
        s.name = profit_name
        df_i = s.to_frame().reset_index()
        logger.info(f'df_i: {len(df_i)}')

        # 20231016 排名区间内基金类型发生变更，则不统计指标值，不参与排名
        s_fund_changed = get_fund_changed(df_type_change, firstday, report_date)
        logger.info(f's_fund_changed: {len(s_fund_changed)}')
        df_i = df_i[~df_i['InnerCode'].isin(s_fund_changed)]
        logger.info(f'[del_type_changed] df_i: {len(df_i)}')

        df_target = process_rank(df_i, df_type, profit_name, rank_name, df_target)

    # 20230605 对于单一类型下参与排名的样本不超过10的，不进行排名
    name_lst = ['RankYM1', 'RankYM2', 'RankYM3', 'Rank6M', 'Rank1Y', 'Rank2Y', 'Rank3Y', 'Rank4Y',
                'Rank5Y', 'Rank6Y', 'Rank7Y', 'Rank8Y', 'Rank9Y', 'Rank10Y']
    for i in name_lst:
        df_target[i] = df_target[i].apply(lambda x: None if not pd.isna(x) and int(x.split('/')[-1]) < 10 else x)

    logger.info(f'df_target: {len(df_target)}')
    logger.info(df_target.head())

    return df_target


# 近N年排名
def process_rank(df_i, df_type, profit_name, rank_name, df_target):
    # InnerCode FundTypeCode TotalProfitXXX
    df_i = df_i.join(df_type.set_index('InnerCode'), on='InnerCode')
    df_i = calc_rank(df_i, profit_name, rank_name)
    df_target = df_target.join(df_i[['InnerCode', profit_name, rank_name]].set_index('InnerCode'),
                               on='InnerCode')
    return df_target


def calc_rank(df_i, profit_name, rank_name):
    df_i['rank'] = df_i.groupby('FundTypeCode')[profit_name].rank(ascending=False, method='min')
    s = df_i.groupby('FundTypeCode')[profit_name].count()
    s.name = 'cnt'
    df_cnt = s.to_frame()

    df_i = df_i.join(df_cnt, on='FundTypeCode')
    logger.info(df_i.head())
    df_i[rank_name] = df_i.apply(lambda x: str(int(x['rank'])) + '/' + str(int(x['cnt'])), axis=1)
    return df_i


def write_db(df):
    table_name = 'SHZQ_CLS_BD_TotalProfit'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')
        report_date = df.iloc[0]['EndDate']

        sql_del = f'''delete from {table_name} where EndDate='{report_date}' '''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data delete done: {report_date}')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def cls_bd_totalprofit():
    logger.info(f'cls_bd_totalprofit ---------------------------------------------')

    flag, run_day, report_date = check_date()
    logger.info(f'flag: {flag}  run_day: {run_day}')

    # flag, report_date = True, '2023-09-30' # debug

    if flag:
        try:
            logger.info(f'report_date: {report_date}')
            df = read_data(report_date)
            write_db(df)
        except Exception as e:
            logger.error(e)
            logger.error(traceback.format_exc())


if __name__ == '__main__':
    cls_bd_totalprofit()
