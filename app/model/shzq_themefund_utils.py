import pdb

from app.common.log import logger
import pandas as pd
import numpy as np
import re
import json

# jywinnet
tn_basic_info = 'SHZQ_ThemeFund_BasicInfo'  # 主题基金基础表
tn_stock_select = 'SHZQ_ThemeFund_StockPoolSelect'  # 主题基金-自选指数
tn_stock_upload = 'SHZQ_ThemeFund_StockPoolUpload'  # 主题基金-上传成分股表
tn_fund_select = 'SHZQ_ThemeFund_FundPoolSelect'  # 主题基金-自选基金
tn_fund_upload = 'SHZQ_ThemeFund_FundPoolUpload'  # 主题基金-上传基金池表
tn_mfe_pubfundratingrank = 'MFE_PubFundRatingRank'
tn_fund_typechange = 'MFE_FundTypeChangeII'  # 20230412
tn_fund_type = 'MFE_FundTypeII'  # 20230412
tn_keystock_concentration = 'SHZQ_Fund_KeyStock_Concentration'

# jydb
tn_fundarchives = 'MF_FundArchives'
tn_index_component = 'LC_IndexComponent'  # 指数成份
tn_index_component_hk = 'HK_IndexComponent'  # 港股指数成份
tn_fund_keystock = 'MF_KeyStockPortfolio'
tn_fund_stockdetail = 'MF_StockPortfolioDetail'
tn_lc_code_relationship = 'LC_CodeRelationship'  # 港股和A股的关系

# zhijunfund
tn_fund_info = 'fund_information'
tn_collect_fund = 'collect_fund'
tn_manager_funds = 'manager_funds'
tn_interval_return = 'mf_interval_return'
tn_drawdown = 'mf_maximum_drawdown'
tn_assetallocation = 'fund_assetallocation'

# 20230717 标准主题包括上海证券和财联社主题，基金类型限定为固定的7种类型（3种主动型和4种被动型）
active_type = [101010, 111010, 111020]  # 普通股票、偏股混合、灵活配置混合
passive_type = [102010, 102020, 112010, 112020]  # 标准指数股票、增强指数股票、标准指数混合、增强指数混合


def get_main_mapping(engine_jydb):
    s = get_main_fund(engine_jydb)
    main_lst = s.tolist()

    sql = f'''select distinct InnerCode, MainCode from {tn_fundarchives} 
              where EstablishmentDate is not null
    '''
    df = pd.read_sql(sql, engine_jydb)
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


# 20230424 通过查表的方式，获取最新报告期日期
def get_end_latest(fund_source_type, if_latest_report, report_year, report_type, engine_jywinnet):
    table_name = 'SHZQ_ThemeFund_ReportDate'
    sql = f'''select ReportType, max(ReportDate) as ReportDate 
              from {table_name}
              group by ReportType
    '''
    df_end_latest = pd.read_sql(sql, engine_jywinnet)
    logger.info(f'df_end_latest: {len(df_end_latest)}')

    report_date_dict = {1: {1: '-03-31', 2: '-06-30', 3: '-09-30', 4: '-12-31'},
                        2: {1: '-12-31', 2: '-06-30'}}

    end_latest = df_end_latest[df_end_latest['ReportType'] == fund_source_type]['ReportDate'].iloc[0]
    rating_end_date = df_end_latest[df_end_latest['ReportType'] == 1]['ReportDate'].iloc[0]
    end_date_all = df_end_latest[df_end_latest['ReportType'] == 2]['ReportDate'].iloc[0]

    if if_latest_report == 1:
        end = end_latest
    else:
        end = str(report_year) + report_date_dict.get(fund_source_type).get(report_type)

    end = str(end)
    rating_end_date = str(rating_end_date)
    end_date_all = str(end_date_all)

    # 20250324 对于报告日期为季度的，全持仓数据的截止日期需要往前取
    # min(小于等于这个季度截止日期的最大一期年度/半年度日期,SHZQ_ThemeFund_ReportDate中的年度/半年度日期)
    # 因为存在特殊情况，用户指定了季报日期如24-12-31，但这个日期下的年报/半年报还没披露；
    if end.endswith('-06-30') or end.endswith('-12-31'):
        end_date_all2 = end
    elif end.endswith('-03-31'):
        end_date_all2 = str(int(end[:4]) - 1) + '-12-31'
    else:  # if end.endswith('-09-30')
        end_date_all2 = end[:4] + '-06-30'
    end_date_all = min(end_date_all, end_date_all2)

    return end, rating_end_date, end_date_all


# 20230301 收益率和回撤数据，如果非交易日无数据，则取上一个交易日数据
def get_report_trading_day(end_date, engine_jydb):
    sql = f'''
        select date_format(TradingDate, '%%Y-%%m-%%d') as TradingDate 
        from QT_TradingDayNew
        where SecuMarket=83 and IfTradingDay=1 and TradingDate<='{end_date}'
    '''
    df_trading_day = pd.read_sql(sql, engine_jydb)
    logger.info(f'df_trading_day: {len(df_trading_day)}')
    # logger.info(df_trading_day.head(3))

    df_td = df_trading_day.sort_values(by=['TradingDate'], ascending=False, inplace=False)  # 降序
    if end_date[:10] in df_td['TradingDate'].values:
        date_t = end_date[:10]
    else:
        date_t = df_td[df_td['TradingDate'] < end_date[:10]].iloc[0]['TradingDate']
    return date_t


def get_main_fund(engine_jydb):
    sql = f'''select distinct InnerCode, EstablishmentDate, SecuCode, MainCode from {tn_fundarchives} 
              where EstablishmentDate is not null
    '''
    df = pd.read_sql(sql, engine_jydb)
    logger.info(f'[get_main_fund] df: {len(df)}')

    # 第一部分：SecuCode=MainCode的基金
    df_1 = df[df['SecuCode'] == df['MainCode']]
    logger.info(f'main_fund_1:{len(df_1)}')

    # 第二部分：主代码为虚拟代码的，取最早的一个代码
    df_2 = df[~df['MainCode'].isin(df_1['MainCode'])]
    s_tmp = df_2.groupby('MainCode')['EstablishmentDate'].min()
    s_tmp.name ='EstablishDate'
    df_2 = df_2.join(s_tmp, on='MainCode')
    df_2 = df_2[df_2['EstablishmentDate'] == df_2['EstablishDate']]
    logger.info(f'main_fund_2:{len(df_2)}')
    # logger.info(df_2)

    s = df_1['InnerCode'].append(df_2['InnerCode'], ignore_index=True)
    logger.info(f'main_fund:{len(s)}')
    return s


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


# 获取主题成分股 --------------------------------------------------------
def get_stocks(stock_range_type, theme_id, plate_id, engine_jywinnet, engine_jydb):
    if stock_range_type == 1:  # 指数
        # 获取指数信息
        sql = f'''select distinct IndexInnerCode from {tn_stock_select} where ThemeId='{theme_id}' '''
        df_index = pd.read_sql(sql, engine_jywinnet)
        logger.info(f'df_index: {len(df_index)}')
        if len(df_index) == 0:
            df_stocks = pd.DataFrame()
            logger.info(f'ThemeId={theme_id}: IndexInnerCode not found!')
        else:
            codes = [str(i) for i in df_index['IndexInnerCode'].values]
            codes = ','.join(codes)
            # 获取指数对应的股票
            sql = f'''select distinct SecuInnerCode as StockInnerCode from {tn_index_component} 
                        where IndexInnerCode in ({codes}) and Flag=1
                        union
                        select distinct SecuInnerCode as StockInnerCode from {tn_index_component_hk} 
                        where IndexInnerCode in ({codes}) and Flag=1
            '''
            df_stocks = pd.read_sql(sql, engine_jydb)
    elif stock_range_type == 2:  # 手动上传
        sql = f'''select distinct StockInnerCode from {tn_stock_upload} 
                    where ThemeId='{theme_id}'
                '''
        df_stocks = pd.read_sql(sql, engine_jywinnet)
    elif stock_range_type == 3:  # 财联社-板块成分股
        table_name = 'SHZQ_ThemeFund_Cls_PlateStock'
        sql = f'''select distinct StockInnerCode, date_format(StartDate, '%%Y-%%m-%%d') as StartDate, 
                                                  date_format(ExpireDate, '%%Y-%%m-%%d') as ExpireDate 
                  from {table_name} 
                  where PlateId='{plate_id}' and StockInnerCode is not null
               '''
        df_stocks = pd.read_sql(sql, engine_jywinnet)
    else:
        logger.error(f'stock_range_type not in (1,2,3)')
        df_stocks = pd.DataFrame()

    return df_stocks


# 获取基金数据 # 1-全部基金，2-自选基金，3-手动上传 ------------------------------
def get_funds(fund_range_type, theme_id, user_id, engine_jywinnet, engine_zhijunfund):
    if fund_range_type == 1:  # 1-全部基金 20230413: 去掉限定条件 ListedState=1  添加条件-起始日期不为空
        sql = f'''select distinct InnerCode, SecuCode 
                  from {tn_fund_info} 
                  where StartDate is not null
              '''
        df_funds = pd.read_sql(sql, engine_zhijunfund)
        logger.info(f'df_funds: {len(df_funds)}')
        if len(df_funds) == 0:
            logger.info(f'fund in {tn_fund_info} not found!')
    elif fund_range_type == 2:  # 2-自选基金
        # 获取分组
        sql = f'''select distinct GroupId 
                  from {tn_fund_select} 
                  where ThemeId='{theme_id}'
              '''
        df_groups = pd.read_sql(sql, engine_jywinnet)
        logger.info(f'df_groups: {len(df_groups)}')
        if len(df_groups) == 0:
            logger.info(f'ThemeId={theme_id}: GroupId not found!')
            df_funds = pd.DataFrame()
        else:
            group_id = [str(i) for i in df_groups['GroupId'].values]
            group_id = ','.join(group_id)
            # 获取基金
            sql = f'''select distinct InnerCode, SecuCode 
                      from {tn_collect_fund} 
                      where user_id={user_id} and group_id in ({group_id})
                  '''
            df_funds = pd.read_sql(sql, engine_zhijunfund)
            logger.info(f'df_funds: {len(df_funds)}')
            if len(df_funds) == 0:
                logger.info(f'user_id={user_id}, group_id={group_id}: fund in {tn_collect_fund} not found!')
    elif fund_range_type == 3:  # 3-手动上传
        sql = f'''select distinct InnerCode, SecuCode 
                    from {tn_fund_upload} 
                    where ThemeId='{theme_id}'
                '''
        df_funds = pd.read_sql(sql, engine_jywinnet)
        logger.info(f'df_funds: {len(df_funds)}')
        if len(df_funds) == 0:
            logger.info(f'ThemeId={theme_id}: InnerCode in {tn_fund_upload} not found!')
    else:
        logger.error(f'fund_range_type not in (1,2,3)')
        df_funds = pd.DataFrame()

    return df_funds


# 成立时长筛选 ----------------------------------------
def filter_duration(df_funds, date_range_type, month_num, month_num_max, end_date, engine_zhijunfund):
    # 查询成立日期  20221207: 去掉限定条件 ListedState=1
    # 20230609 xss:取转型后的成立日期（对应智君表中的 orig_startdate）
    sql = f'''select distinct InnerCode, orig_startdate as StartDate, ChiName, ChiNameAbbr, Size, Manager, MainCode, 
                total_size as SizeTotal
              from {tn_fund_info}                 
    '''
    df_funds_start = pd.read_sql(sql, engine_zhijunfund)
    logger.info(f'df_funds_start: {len(df_funds_start)}')
    if len(df_funds_start) == 0:
        logger.info(f'[filter_duration] fund in {tn_fund_info} not found!')
        df_funds_target = pd.DataFrame()
        return df_funds_target, df_funds_start

    # 添加列：成立日期
    df_funds_target = df_funds.join(df_funds_start.set_index('InnerCode')[['StartDate']], on='InnerCode')

    # 1 转换日期
    df_funds_target['EndDate'] = end_date
    df_funds_target['EndDate'] = pd.to_datetime(df_funds_target['EndDate'], format='%Y-%m-%d')
    # df_funds_target['StartDate'] = df_funds_target['StartDate'].astype('str')
    # df_funds_target['StartDate'] = pd.to_datetime(df_funds_target['StartDate'], format='%Y-%m-%d')

    # 2 计算差值--月数
    df_funds_target['MonthCnt'] = (df_funds_target['EndDate'] - df_funds_target['StartDate']) / np.timedelta64(1, 'M')
    df_funds_target = df_funds_target[~pd.isna(df_funds_target['MonthCnt'])]  # 20230426
    df_funds_target['MonthCnt'] = df_funds_target['MonthCnt'].astype('int')

    # 3 筛选符合条件的
    logger.info(f'month_num: {month_num}  month_num_max: {month_num_max}')
    if date_range_type == 1:  # 基金成立时间范围类型： 1-大于等于，2-小于，3-介于[,)
        df_funds_target = df_funds_target[df_funds_target['MonthCnt'] >= month_num]
        logger.info(f'date_range_type: >=')
    elif date_range_type == 2:
        df_funds_target = df_funds_target[df_funds_target['MonthCnt'] < month_num]
        logger.info(f'date_range_type: <')
    elif date_range_type == 3:
        df_funds_target = df_funds_target[
            (month_num <= df_funds_target['MonthCnt']) & (df_funds_target['MonthCnt'] < month_num_max)]
        logger.info(f'date_range_type: [,)')
    else:
        logger.error(f'date_range_type not in (1,2,3)')
        df_funds_target = pd.DataFrame()

    return df_funds_target, df_funds_start


# 基金类型筛选 ----------------------------------
def filter_fundtype(end_date, df_funds_target, if_standard_theme, fund_source_type, fund_type, engine_jywinnet, engine_zhijunfund):
    # 查询基金分类
    sql = f'''select distinct a.InnerCode, a.FundType, b.FundTypeName
                from {tn_fund_typechange} a
                left join {tn_fund_type} b on a.FundType=b.FundTypeCode
                where a.StartDate <= '{end_date}' and (a.EndDate is null or a.EndDate > '{end_date}')
            '''
    df_fund_type = pd.read_sql(sql, engine_jywinnet)
    logger.info(f'df_fund_type: {len(df_fund_type)}')

    df_funds_target = df_funds_target.join(df_fund_type.set_index('InnerCode'), on='InnerCode')  # 默认左连接

    if if_standard_theme == 1:
        type_lst = active_type + passive_type
    else:
        type_lst = [int(i) for i in fund_type.split(',')]
        logger.info(f'type_lst: {len(type_lst)} {type_lst[:2]}')
    # df_funds_target: InnerCode SecuCode FundType FundTypeName
    df_funds_target = df_funds_target[df_funds_target['FundType'].isin(type_lst)]
    logger.info(f'[target_type] df_funds_target: {len(df_funds_target)}')

    if if_standard_theme == 1:
        # 20240521 新增需求变动：剔除ETF联接基金 jydb.MF_FundArchives.Type=8
        sql = f'''select distinct InnerCode
                  from jydb.{tn_fundarchives}                
                  where Type=8
        '''
        df_etf_lj = pd.read_sql(sql, engine_jywinnet)
        logger.info(f'df_etf_lj: {len(df_etf_lj)}')

        df_funds_target = df_funds_target[~df_funds_target['InnerCode'].isin(df_etf_lj['InnerCode'])]
        logger.info(f'[del_etf_lj] df_funds_target: {len(df_funds_target)}')

        # 灵活配置混合基金 股票仓位需满足：近4个报告期都>=50% and 至少3个报告期>=60%
        def process_lhpzhh(df_funds_target):
            df_tmp = df_funds_target[df_funds_target['FundType'] == 111020]
            if len(df_tmp) == 0:
                return df_funds_target

            lhpz_code = df_tmp['SecuCode'].drop_duplicates()
            logger.info(f'lhpz_code: {len(lhpz_code)}')

            code_sql_str = str(tuple(lhpz_code)).replace(',)', ')')
            date_lst = get_lastest_report_date(fund_source_type, end_date, 4)
            date_sql_str = str(tuple(date_lst)).replace(',)', ')')
            sql = f'''
                    select SecuCode, ratio_nv
                    From {tn_assetallocation}
                    where SecuCode in {code_sql_str} and report_date in {date_sql_str} and asset_type_code=10020
            '''
            df_asset = pd.read_sql(sql, engine_zhijunfund)
            logger.info(f'[process_lhpzhh] df_asset: {len(df_asset)}')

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
            df_funds_target = df_funds_target[~df_funds_target['SecuCode'].isin(not_target)]
            return df_funds_target

        df_funds_target = process_lhpzhh(df_funds_target)
        logger.info(f'[process_lhpzhh] df_funds_target: {len(df_funds_target)}')

    return df_funds_target, df_fund_type


def filter_cover(end_date, end_date_all, coverage_ratio, stock_range_type, fund_source_type, df_stocks,
                 df_funds_target, engine_jydb, statis_flag=False):
    report_total_max = max([i.get('coverRatioLatelyNum') for i in coverage_ratio])
    logger.info(f'report_total_max: {report_total_max}')

    # 获取港股和A股的对应关系：港股的规模合并到A股
    sql = f'''
                    select InnerCode, RelatedInnerCode
                    From {tn_lc_code_relationship}
                    where Market=72
            '''
    df_codeship = pd.read_sql(sql, engine_jydb)
    logger.info(f'df_codeship: {len(df_codeship)}')
    codeship = dict(zip(df_codeship['RelatedInnerCode'], df_codeship['InnerCode']))

    def combine_hk(df):
        # InnerCode, SecuCode, FundType FundTypeName, StockInnerCode, MarketValue, report_date
        if pd.isna(df['MarketValue']).all():
            return df
        df = df.replace({'StockInnerCode': codeship})
        df = df.groupby(['InnerCode', 'SecuCode', 'FundType', 'FundTypeName', 'StockInnerCode', 'report_date'])[
            'MarketValue'].sum()
        df = df.reset_index()

        return df

    # 计算某个基金某个报告期的主题覆盖率
    def compute_ratio(df):
        # df 需包含字段 StockInnerCode, MarketValue
        total = sum(df['MarketValue'].values)
        if stock_range_type == 3:  # 财联社
            # r_d = df.iloc[0]['report_date']  # 获取不到字段
            r_d = df.name[2]  # name 属性为分组字段值，类型为元组 （xx, xx, xx）
            cfg = df_stocks[df_stocks['ExpireDate'] > r_d]['StockInnerCode']  # 20230601 暂不限定成分股纳入日期
            # cfg = df_stocks[(df_stocks['StartDate'] <= r_d) & (df_stocks['ExpireDate'] > r_d)]['StockInnerCode']
        else:
            cfg = df_stocks['StockInnerCode']

        hit_total = sum(df[df['StockInnerCode'].isin(cfg)]['MarketValue'].values)
        ratio = hit_total / total
        return ratio

    # 查询基金重仓股、全持仓
    # 20230609 计算覆盖率时，使用 市值MarketValue 取代 占比ratio_nv，精确度更高
    # 20230717 计算覆盖率时，主题的重仓和全持仓同时计算并存储
    def get_sql_str(source_type, target_cnt, date_lst):
        report_str = '"' + '","'.join(date_lst) + '"'
        if source_type == 1:  # 1-季报  重仓股
            if target_cnt < 8000:  # 为了提高查询效率，目标基金个数小于某个数时，限定sql查询条件
                codes = str(tuple(df_funds_target['InnerCode'])).replace(',)', ')')
                sql = f'''select InnerCode, StockInnerCode, MarketValue, date_format(ReportDate, '%%Y-%%m-%%d') as report_date
                                    from {tn_fund_keystock} 
                                    where InnerCode in {codes} and ReportDate in ({report_str}) 
                                '''
            else:
                sql = f'''select InnerCode, StockInnerCode, MarketValue, date_format(ReportDate, '%%Y-%%m-%%d') as report_date 
                                    from {tn_fund_keystock} 
                                    where ReportDate in ({report_str})
                                '''
        else:  # 全持仓
            if target_cnt < 8000:
                codes = str(tuple(df_funds_target['InnerCode'])).replace(',)', ')')
                sql = f'''select InnerCode, StockInnerCode, MarketValue, date_format(ReportDate, '%%Y-%%m-%%d') as report_date 
                                    from {tn_fund_stockdetail} 
                                    where InnerCode in {codes} and ReportDate in ({report_str})
                                '''
            else:
                sql = f'''select InnerCode, StockInnerCode, MarketValue, date_format(ReportDate, '%%Y-%%m-%%d') as report_date 
                                    from {tn_fund_stockdetail} 
                                    where ReportDate in ({report_str})
                                '''
        return sql

    fund_target_cnt = len(df_funds_target)

    # 获取最近N个报告期-日期：N=report_total
    report_date_lst = get_lastest_report_date(fund_source_type, end_date, report_total_max)

    def calc_coverage():
        sql = get_sql_str(fund_source_type, fund_target_cnt, report_date_lst)
        df_ratio = pd.read_sql(sql, engine_jydb)
        logger.info(f'df_ratio: {len(df_ratio)}')

        df = df_funds_target.join(df_ratio.set_index('InnerCode'), on='InnerCode')
        logger.info(f'df: {len(df)}')
        df = combine_hk(df)
        logger.info(f'[combine_hk] df: {len(df)}')

        df = df.groupby(['InnerCode', 'SecuCode', 'report_date']).apply(compute_ratio)
        df.name = 'coverage'
        df = df.reset_index()  # series -> dataframe
        return df

    if statis_flag:
        df = calc_coverage()
        report_key_lst = None
        report_all_lst = None
        df_key = None
        df_all = None
    else:
        # 计算重仓
        report_key_lst = get_lastest_report_date(1, end_date, 12)
        sql = get_sql_str(1, fund_target_cnt, report_key_lst)
        df_ratio = pd.read_sql(sql, engine_jydb)
        logger.info(f'df_ratio: {len(df_ratio)}')

        if len(df_ratio) == 0:
            logger.info(f'no key_ratio')
            df = pd.DataFrame()
            report_key_lst = None
            report_all_lst = None
            df_key = None
            df_all = None
            return df, report_key_lst, report_all_lst, df_key, df_all

        # InnerCode, SecuCode, FundType FundTypeName, StockInnerCode, MarketValue, report_date
        df_key = df_funds_target.join(df_ratio.set_index('InnerCode'), on='InnerCode')
        logger.info(f'df_key: {len(df_key)}')
        df_key = combine_hk(df_key)
        logger.info(f'[combine_hk] df_key: {len(df_key)}')
        # logger.info(type(df_key))
        # logger.info(df_key)

        df_key = df_key.groupby(['InnerCode', 'SecuCode', 'report_date']).apply(compute_ratio)
        df_key.name = 'coverage'
        df_key = df_key.reset_index()  # series -> dataframe
        logger.info(f'[coverage] df_key: {len(df_key)}')

        # 计算全持仓
        logger.info(f'end_date_all: {end_date_all}')  # 年报、半年报截至日期
        report_all_lst = get_lastest_report_date(2, end_date_all, 6)  # 20250324
        # report_all_lst = get_lastest_report_date(2, end_date, 6)  # 20240906 修改

        sql = get_sql_str(2, fund_target_cnt, report_all_lst)
        # logger.info(sql)
        df_ratio = pd.read_sql(sql, engine_jydb)
        logger.info(f'df_ratio: {len(df_ratio)}')

        if len(df_ratio) == 0:
            logger.info(f'no all_ratio')
            df = pd.DataFrame()
            report_key_lst = None
            report_all_lst = None
            df_key = None
            df_all = None
            return df, report_key_lst, report_all_lst, df_key, df_all

        df_all = df_funds_target.join(df_ratio.set_index('InnerCode'), on='InnerCode')
        logger.info(f'df_all: {len(df_all)}')
        df_all = combine_hk(df_all)
        logger.info(f'[combine_hk] df_all: {len(df_all)}')
        # pdb.set_trace()

        df_all = df_all.groupby(['InnerCode', 'SecuCode', 'report_date']).apply(compute_ratio)
        df_all.name = 'coverage'
        df_all = df_all.reset_index()  # series -> dataframe
        logger.info(f'[coverage] df_all: {len(df_all)}')

        if (fund_source_type == 1 and report_total_max > 12) or (fund_source_type == 2 and report_total_max > 6):
            df = calc_coverage()
        elif fund_source_type == 1:
            df = df_key[df_key['report_date'].isin(report_date_lst)]
        else:
            df = df_all[df_all['report_date'].isin(report_date_lst)]

    logger.info(f'[coverage] df: {len(df)}')
    # 统计满足覆盖率指标的报告期个数 ----------------------------------------------
    # 20230811 同时满足多个条件
    fund_target = set()
    report_d = df['report_date'].drop_duplicates().sort_values(ascending=False)
    logger.info(f'report_d: {len(report_d)}')
    # pdb.set_trace()

    for cond in coverage_ratio:
        total_num = cond.get('coverRatioLatelyNum')
        least_num = cond.get('coverRatioLeastNum')
        cover_ratio = cond.get('coverRatioLeastRatio') / 100
        logger.info(f'total_num: {total_num}  least_num: {least_num}  cover_ratio: {cover_ratio}')

        dd = report_d.iloc[total_num - 1]
        logger.info(f'dd: {dd}')

        # df: InnerCode, SecuCode, report_date, coverage
        df_tmp = df[df['report_date'] >= dd]
        logger.info(f'df_tmp: {len(df_tmp)}')

        df_tmp = df_tmp[df_tmp['coverage'] >= cover_ratio]
        if len(df_tmp) == 0:
            logger.info(f'after cover_ratio_filter: no fund found!')
            df = pd.DataFrame()
            report_key_lst = None
            report_all_lst = None
            df_key = None
            df_all = None
            return df, report_key_lst, report_all_lst, df_key, df_all

        logger.info(f'[coverage_filter] df_tmp: {len(df_tmp)}')
        del df_tmp['coverage']

        # InnerCode, SecuCode, report_date
        df_tmp = df_tmp.groupby(['InnerCode', 'SecuCode']).count().reset_index()
        logger.info(f'[report_cnt] df_tmp: {len(df_tmp)}')

        df_tmp = df_tmp[df_tmp['report_date'] >= least_num]
        if len(fund_target) == 0:
            fund_target = set(df_tmp['InnerCode'])
        else:
            fund_target = set(df_tmp['InnerCode']) & fund_target

        if len(fund_target) == 0:
            break

    logger.info(f'fund_target: {len(fund_target)}')
    df = df[df['InnerCode'].isin(fund_target)]
    del df['coverage']
    del df['report_date']
    logger.info(f'df: {len(df)}')

    df = df.drop_duplicates()
    logger.info(f'[drop_duplicates] df: {len(df)}')

    # df: InnerCode, SecuCode
    return df, report_key_lst, report_all_lst, df_key, df_all


def process_fm(df, df_manager_funds):
    # 根据基金经理名称，获取基金经理代码： 刘斌 龙昌伦 -> 101001623 101005148
    # 20221213：处理含有英文名称的情况，实现的方案把连续的英文作为一个名称，目前未发现多个英文名的情况，可以满足需求
    def contains_letter(manager):
        res = re.findall(r'[A-Za-z]', manager)
        if len(res):
            return True
        else:
            return False

    def get_letter(manager):
        res = re.findall(r'[A-Za-z ]+', manager)
        names = []
        for i in res:
            if i.strip():
                names.append(i.strip())
        names.extend(re.sub(r'[A-Za-z ]+', ' ', manager).split())
        return names

    def personal_code(series):
        manager = series['Manager']
        secucode = series['SecuCode']

        if pd.isna(manager):
            return ''

        if contains_letter(manager):
            name_lst = get_letter(manager)
        else:
            name_lst = [i for i in manager.strip().split(' ')]

        df_tmp = df_manager_funds[df_manager_funds['SecuCode'] == secucode].to_dict(orient='list')
        d = dict(zip(df_tmp['Manager'], df_tmp['ManagerCode']))
        result = [str(d.get(i)) for i in name_lst]
        result = ' '.join(result).strip()
        return result

    # df_tmp = df[['SecuCode', 'Manager']].apply(func=personal_code, args=(df_manager_funds,), axis=1)
    df_tmp = df[['SecuCode', 'Manager']].apply(func=personal_code, axis=1)
    df_tmp.name = 'ManagerCode'

    df_tmp = df_tmp.reset_index()
    df = df.join(df_tmp.set_index('index'))

    # 20230718 基金经理 ES存储改为mysql存储
    def convert(s):
        m = s['Manager']
        m_c = s['ManagerCode']
        if pd.isna(m):
            fm_info = [{'name': None, 'personalCode': None}]
        else:
            fm_info = []
            for i, j in zip(m.split(), m_c.split()):
                if j != 'None':
                    fm_info.append({'name': i, 'personalCode': int(j)})
                else:
                    logger.error(f'[Manager:{i}] ManagerCode is {j}')
        fm_info = json.dumps(fm_info)
        return fm_info

    df['ManagerCode'] = df.apply(convert, axis=1)
    df = df.rename(columns={'ManagerCode': 'ManagerInfo'})
    df['Manager'] = df.apply(lambda x: '|'.join(x['Manager'].split()) if not pd.isna(x['Manager']) else x['Manager']
                             , axis=1)

    return df
