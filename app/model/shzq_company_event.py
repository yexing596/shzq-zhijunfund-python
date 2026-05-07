#! usr/bin/env python3
# -*- coding:utf-8 -*-

from dateutil.relativedelta import relativedelta
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import DbUtil
from datetime import datetime


# 20240120 基金公司重大事项变动
# 更新频率: 每天早上8点


def write_db(df, EventTypeCode):
    table_name = 'SHZQ_Company_Event'
    n = len(df)
    logger.info(f'df_db: {n}')
    if n > 0:
        # 删除旧数据
        engine = DbUtil.get_engine('jywinnet')

        sql_del = f'''delete from {table_name} where EventTypeCode = {EventTypeCode}'''
        with engine.connect() as conn:
            conn.execute(sql_del)
        logger.info(f'old_data all delete done')

        # 插入新数据
        df.to_sql(table_name, engine, if_exists='append', index=False)
        logger.info(f'new_data write done')
    else:
        logger.info(f'no new_data')


def shzq_company_event1(engine):
    start_date = pd.to_datetime('1990-01-01')
    sql2 = """
    select a.InvestAdvisorCode, a.InfoPublDate PubDate, a.Name as ManagerName, a.Incumbent, a.AccessionDate,
    a.DimissionDate, b.Code as PostCode, c.MS as PostName from jydb.MF_AdvisorPersonnel a
    left join jydb.MF_AdvisorPersonnel_SE b on a.ID = b.ID and b.TypeCode=1
    left join jydb.CT_SystemConst c on c.DM = b.Code and c.LB=1182
    where (AccessionDate >= '{0}' or DimissionDate >= '{0}') and b.Code in (1, 2, 10, 12, 510)""".format(start_date)
    pdf1 = pd.read_sql(sql2, engine)

    def func1(r):
        ret_str = ""
        if pd.notnull(r['AccessionDate']) and pd.notnull(r['DimissionDate']):
            ret_str = r['DimissionDate']
        elif pd.notnull(r['AccessionDate']):
            ret_str = r['AccessionDate']
        elif pd.notnull(r['DimissionDate']):
            ret_str = r['DimissionDate']
        else:
            return None
        return ret_str

    if len(pdf1) > 0:
        pdf1['ChangeDate'] = pdf1.apply(func1, axis=1)
        pdf1 = pdf1[pdf1['ChangeDate'].notna()]
        pdf1.loc[pdf1['ChangeDate'] == pdf1['DimissionDate'], 'PubDate'] = pdf1['DimissionDate']

        fund_cat_pdf = pd.read_sql("""
        select InvestAdvisorCode,InvestAdvisorName,InvestAdvisorAbbrName from jydb.MF_InvestAdvisorOutline
        """, engine)
        pdf2 = pdf1.merge(fund_cat_pdf, on='InvestAdvisorCode', how='inner')

        # 判断是否同时为基金经理
        sql_str2 = """
        select PersonalCode, ChineseName as ManagerName, company_code as InvestAdvisorCode, 
        funds_under_management as FundsNumber, size as Size 
        from zhijunfund.fund_manager_information where funds_under_management > 0
        """
        pdf3 = pd.read_sql(sql_str2, engine)

        pdf_result = pdf2.merge(pdf3, on=["InvestAdvisorCode", "ManagerName"], how="left")

        def func(r):
            ret_str = ""
            if pd.notnull(r['ManagerName']) and pd.notnull(r['ChangeDate']) and pd.notnull(r['PostName']):
                dt_str = r['ChangeDate'].strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月', 1) + '日'
                dt_str2 = r['AccessionDate'].strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月', 1) + '日'
                if pd.notnull(r['DimissionDate']):
                    dir_str = "不再担任"
                    dir_dt_str = "上任"
                else:
                    dir_str = "担任"
                    dir_dt_str = "到任"
                if pd.notnull(r['PersonalCode']):  # 同时为基金经理
                    if pd.notnull(r['Size']):
                        ss = round(r['Size'] / 100000000, 2)
                        if dir_dt_str == "上任":
                            ret_str = f"{r['InvestAdvisorAbbrName']}公司{r['ManagerName']}于{dt_str}{dir_str}{r['PostName']},{dir_dt_str}时间为{dt_str2},{r['ManagerName']}同时为基金经理，目前在管产品{r['FundsNumber']}只,在管规模为{ss}亿元"
                        elif dir_dt_str == "到任":
                            ret_str = f"{r['InvestAdvisorAbbrName']}公司{r['ManagerName']}于{dt_str}{dir_str}{r['PostName']},{r['ManagerName']}同时为基金经理，目前在管产品{r['FundsNumber']}只,在管规模为{ss}亿元"
                    else:
                        if dir_dt_str == "上任":
                            ret_str = f"{r['InvestAdvisorAbbrName']}公司{r['ManagerName']}于{dt_str}{dir_str}{r['PostName']},{dir_dt_str}时间为{dt_str2},{r['ManagerName']}同时为基金经理，目前在管产品{r['FundsNumber']}只"
                        elif dir_dt_str == "到任":
                            ret_str = f"{r['InvestAdvisorAbbrName']}公司{r['ManagerName']}于{dt_str}{dir_str}{r['PostName']},{r['ManagerName']}同时为基金经理，目前在管产品{r['FundsNumber']}只"
                else:
                    if dir_dt_str == "上任":
                        ret_str = f"{r['InvestAdvisorAbbrName']}公司{r['ManagerName']}于{dt_str}{dir_str}{r['PostName']},{dir_dt_str}时间为{dt_str2}"
                    elif dir_dt_str == "到任":
                        ret_str = f"{r['InvestAdvisorAbbrName']}公司{r['ManagerName']}于{dt_str}{dir_str}{r['PostName']}"

            else:
                return None
            return ret_str

        if len(pdf_result) > 0:
            pdf_result['EventNote'] = pdf_result.apply(func, axis=1)
            pdf_result = pdf_result[pdf_result["EventNote"].notna()]
            pdf_result['EndDate'] = pdf_result['ChangeDate']
            pdf_result['PubDate'] = pdf_result['PubDate']
            pdf_result['EventTypeCode'] = 1
            pdf_result['EventType'] = '高管变动'
            result = pdf_result[['InvestAdvisorCode', 'InvestAdvisorName', 'EndDate', 'PubDate', 'EventTypeCode', 'EventType', 'EventNote']]

    return result


def format_date(d):
    return d.strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月', 1) + '日'


def format_ratio(n):
    return f"{n * 100:.4f}%"


def format_single(row):
    if pd.isna(row['LastEquityRatio']) and not pd.isna(row['EquityRatio']):
        return f"{row['SHName']}持股比例由0%变更为{format_ratio(row['EquityRatio'])}"
    elif not pd.isna(row['LastEquityRatio']) and pd.isna(row['EquityRatio']):
        return f"{row['SHName']}持股比例由{format_ratio(row['LastEquityRatio'])}变更为0%"
    elif abs(row['LastEquityRatio'] - row['EquityRatio']) < 1e-7:
        return "无变化"
    return f"{row['SHName']}持股比例由{format_ratio(row['LastEquityRatio'])}变更为{format_ratio(row['EquityRatio'])}"


def format_group(row):
    return f"{format_date(row['BeginDate'])}{row['InvestAdvisorAbbrName']}{row['Result']}"


def shzq_company_event2(engine):
    df = pd.read_sql("""
    select a.InvestAdvisorCode,c.InvestAdvisorName,c.InvestAdvisorAbbrName,a.BeginDate,a.SHName,a.EquityRatio
    from jydb.MF_AdvisorSH a
    left join jydb.MF_InvestAdvisorOutline c on a.InvestAdvisorCode = c.InvestAdvisorCode
    order by a.InvestAdvisorCode,a.BeginDate,EquityRatio desc
    """, engine)
    df['BeginDate'] = pd.to_datetime(df['BeginDate'])
    invest_columns = ["InvestAdvisorCode", "InvestAdvisorName", "InvestAdvisorAbbrName"]
    df = df.sort_values(by=invest_columns + ["SHName", "BeginDate"])
    # 计算区间
    t1_1 = df[invest_columns + ["BeginDate"]].drop_duplicates().sort_values(by=invest_columns + ["BeginDate"])
    t1_1["LastBeginDate"] = t1_1.groupby(invest_columns)["BeginDate"].shift(1)
    t1_2 = df[invest_columns + ["SHName"]].drop_duplicates()
    t1 = pd.merge(t1_1, t1_2, on=invest_columns, how="outer")

    df = pd.merge(df, t1, on=invest_columns + ["SHName", "BeginDate"], how="right")
    tmp2 = df[invest_columns + ["SHName", "BeginDate", "EquityRatio"]].rename(
        columns={"BeginDate": "LastBeginDate", "EquityRatio": "LastEquityRatio"})
    df = pd.merge(df, tmp2, on=invest_columns + ["LastBeginDate", "SHName"], how="left")
    df = df.dropna(how="all", subset=["LastEquityRatio", "EquityRatio"])
    df = df.sort_values(by=invest_columns + ["BeginDate", "EquityRatio", "LastEquityRatio"],
                        ascending=[True for c in invest_columns] + [True, False, False])
    df["Result"] = df.apply(format_single, axis=1)
    df = df[df["Result"] != "无变化"]

    df = df.groupby(invest_columns + ["BeginDate"])["Result"].agg(lambda x: '；'.join(map(str, x))).reset_index()
    df["EventTypeCode"] = 2
    df["EventType"] = '股东变更'
    df["PubDate"] = df["BeginDate"]
    df["Result"] = df.apply(format_group, axis=1)
    result = df.rename(columns={"BeginDate": "EndDate", "Result": "EventNote"})
    result.drop(columns=["InvestAdvisorAbbrName"], inplace=True)

    return result


def shzq_company_event3(trading_dates, engine):
    def get_trading_day_17th(start, n):
        sql = f'''
        select TradingDate 
        from jydb.QT_TradingDayNew 
        where SecuMarket=83 and IfTradingDay=1 and TradingDate > '{start}' 
        order by TradingDate limit {n}
        '''  # 升序，取最后一个日期
        df = pd.read_sql(sql, engine)
        result = df['TradingDate'].tolist()[-1]
        result = result.strftime('%Y-%m-%d')
        return result

    def get_date_target(cur_dt):
        run_day = cur_dt
        year = run_day.year
        month = run_day.month

        if month < 3:
            report_date = str(year - 1) + '-12-31'
        elif month < 6:
            report_date = str(year) + '-03-31'
        elif month < 9:
            report_date = str(year) + '-06-30'
        else:
            report_date = str(year) + '-09-30'

        # 季报运行日期要求：季度结束后的第17个工作日
        date_target = get_trading_day_17th(report_date, 17)
        date_target = pd.to_datetime(date_target)
        report_date = pd.to_datetime(report_date)

        return date_target, report_date

    result = list()
    for i, cur_dt in enumerate(trading_dates['TradingDate']):
        cur_dt = trading_dates['TradingDate'].iloc[i]
        cur_dt = pd.to_datetime(cur_dt)
        date_target, report_date = get_date_target(cur_dt)
        if cur_dt >= date_target:
            last_report_date = report_date
        else:
            last_report_date = report_date - pd.offsets.QuarterEnd(1)

        # 最后一只产品离任日期>=当天 and 在管产品全部离任
        sql_str1 = """
        select a.InnerCode, a.PersonalCode, a.DimissionDate, a.InfoPublDate PubDate from jydb.MF_FundManagerNew a 
        join (select PersonalCode, Max(DimissionDate) as DimissionDate from jydb.MF_FundManagerNew 
        group by PersonalCode HAVING SUM(CASE when DimissionDate is null then 1 else 0 END) = 0) b  
        on a.PersonalCode = b.PersonalCode and a.DimissionDate = b.DimissionDate 
        where a.DimissionDate >= '{0}' and a.PostName=1
        """.format(cur_dt)
        pdf1 = pd.read_sql(sql_str1, engine).groupby(['PersonalCode']).agg({'DimissionDate': 'max', 'PubDate': 'max'}).reset_index()

        # 最近一个报告期内只管理1只产品基金经理
        sql_str2 = """
        select Count(distinct b.MainCode) as FundNumber, a.PersonalCode  from jydb.MF_FundManagerNew a
        join jydb.MF_FundArchives b on a.InnerCode = b.InnerCode
        where a.AccessionDate <= '{0}' and (a.DimissionDate > '{0}' or a.DimissionDate is null) and a.PostName=1 
        group by a.PersonalCode 
        """.format(last_report_date)
        pdf2 = pd.read_sql(sql_str2, engine)
        pdf3 = pdf1.merge(pdf2, on="PersonalCode", how="inner")

        # 最近一期报告期的基金规模数据
        sql_str3 = """
        select a.manager_code as PersonalCode, a.report_date as LastReportDate, a.size as LastReportSize
        from  zhijunfund.manager_size a where a.report_date = '{0}'
        """.format(last_report_date)
        pdf4 = pd.read_sql(sql_str3, engine)
        pdf5 = pdf3.merge(pdf4, on="PersonalCode", how="inner")

        sql_str33 = """
        SELECT a.manager_code as PersonalCode,
        RANK() OVER (PARTITION BY b.company_code ORDER BY a.size DESC) AS manager_rank
        FROM zhijunfund.manager_size a 
        LEFT JOIN zhijunfund.fund_manager_information b ON a.manager_code = b.PersonalCode
        WHERE a.report_date = '{0}'
        order by b.company_code
        """.format(last_report_date)
        pdf55 = pd.read_sql(sql_str33, engine)
        pdf55 = pdf5.merge(pdf55, on="PersonalCode", how="inner")

        # 基金经理信息
        sql_str2 = """
        select PersonalCode, ChineseName as FundManager,company_code as InvestAdvisorCode, company as InvestAdvisorName, 
        company_simple as InvestAdvisorNameAbbr from zhijunfund.fund_manager_information 
        """
        pdf6 = pd.read_sql(sql_str2, engine).drop_duplicates(['PersonalCode', 'FundManager', 'InvestAdvisorCode'])
        pdf_result = pdf55.merge(pdf6, on="PersonalCode", how="inner")

        def func(r):
            if pd.notnull(r["LastReportSize"]) and pd.notnull(r["FundNumber"]):
                last_report_dt = r['LastReportDate'].strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月',
                                                                                                       1) + '日'
                dim_dt = r['DimissionDate'].strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月', 1) + '日'
                abnormal_str = f"{r['InvestAdvisorNameAbbr']}公司基金经理{r['FundManager']}于{dim_dt}其在管产品全部离任，" \
                               f"截止最新一期季报时点（{last_report_dt}）该基金经理在管产品{r['FundNumber']}只，" \
                               f"在管规模为{round(r['LastReportSize'] / 100000000, 2)}亿元（在公司内排名第{r['manager_rank']}）."
                return abnormal_str
            return None

        if len(pdf_result) > 0:
            pdf_result["EventNote"] = pdf_result.apply(func, axis=1)
            pdf_result = pdf_result[pdf_result["EventNote"].notna()]
            pdf_result['EndDate'] = pdf_result['DimissionDate']
            # pdf_result['PubDate'] = pdf_result['PubDate']
            pdf_result['EventTypeCode'] = 3
            pdf_result['EventType'] = '基金经理在管产品全部离任'
            result.append(pdf_result)

    result = pd.concat(result).reset_index(drop=True)

    idx = result.groupby(['InvestAdvisorCode', 'EndDate', 'FundManager'])['LastReportDate'].idxmax()
    result = result.loc[idx]
    result = result[['InvestAdvisorCode', 'InvestAdvisorName', 'EndDate', 'PubDate', 'EventTypeCode', 'EventType', 'EventNote']].drop_duplicates()

    return result


def shzq_company_event4(trading_dates, engine):
    result = list()
    for i, cur_dt in enumerate(trading_dates['TradingDate']):
        logger.info(i)
        if i + 2 < len(trading_dates['TradingDate']):
            cur_dt = trading_dates['TradingDate'].iloc[i]
            last_3days_dt = trading_dates['TradingDate'].iloc[i + 2]

        sql_str1 = "select b.MainCode, a.PersonalCode, a.Name as FundManager, a.Incumbent, a.AccessionDate, a.DimissionDate " \
                   "from jydb.MF_FundManagerNew a join jydb.MF_FundArchives b on a.InnerCode = b.InnerCode " \
                   "where ((a.AccessionDate >= '{0}' and a.AccessionDate <= '{1}') or " \
                   "(a.DimissionDate >= '{0}' and a.DimissionDate <= '{1}')) and a.PostName = 1".format(last_3days_dt,
                                                                                                        cur_dt)
        pdf1 = pd.read_sql(sql_str1, engine)

        def func1(r):
            ret_str = ""
            if pd.notnull(r['AccessionDate']) and pd.notnull(r['DimissionDate']):
                ret_str = r['DimissionDate']
            elif pd.notnull(r['AccessionDate']):
                ret_str = r['AccessionDate']
            elif pd.notnull(r['DimissionDate']):
                ret_str = r['DimissionDate']
            else:
                return None
            return ret_str

        pdf1['ChangeDate'] = pdf1.apply(func1, axis=1)
        pdf1 = pdf1[pdf1['ChangeDate'].notna()]

        fund_cat_pdf = pd.read_sql("""
        select a.MainCode,b.InvestAdvisorCode,b.InvestAdvisorName,b.InvestAdvisorAbbrName 
        from jydb.MF_FundArchives a
        left join jydb.MF_InvestAdvisorOutline b
        on a.InvestAdvisorCode = b.InvestAdvisorCode
        """, engine)
        pdf2 = pdf1.merge(fund_cat_pdf, on='MainCode', how='inner')

        def func(x, cur_dt):
            df = x.sort_values(by="ChangeDate", ascending=False).reset_index(drop=True)
            # 同一天内变更数量超过3
            pdf11 = df.groupby(["ChangeDate", "InvestAdvisorAbbrName"]).agg(
                {'MainCode': pd.Series.nunique,
                 'PersonalCode': pd.Series.nunique}).reset_index()  # nunique-取唯一的基金经理，唯一基金
            pdf22 = df.groupby(["InvestAdvisorAbbrName"]).agg(
                {'MainCode': pd.Series.nunique, 'PersonalCode': pd.Series.nunique}).reset_index()
            # s1 = pdf11.loc[pdf11['ChangeDate'].idxmax()] --不取最大日期，而是取计算日当日
            pd1 = pdf11[pdf11['ChangeDate'] == cur_dt].reset_index()
            s2 = pdf22.loc[0]
            ret_str = ""
            if len(pd1) > 0 and pd1.loc[0]['MainCode'] >= 3 and len(pdf22) > 0 and s2['MainCode'] >= 5:
                s1 = pd1.loc[0]
                dt_str = s1['ChangeDate'].strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月', 1) + '日'
                ret_str = f"{s1['InvestAdvisorAbbrName']}公司于{dt_str}当天有{s1['MainCode']}只基金的{s1['PersonalCode']}名基金经理发生变动," \
                          f"近3天有{s2['MainCode']}只基金的{s2['PersonalCode']}名基金经理发生变动."
            elif len(pd1) > 0 and pd1.loc[0]['MainCode'] >= 3:
                s1 = pd1.loc[0]
                dt_str = s1['ChangeDate'].strftime('%Y-%m-%d').replace('-', '年', 1).replace('-', '月', 1) + '日'
                ret_str = f"{s1['InvestAdvisorAbbrName']}公司于{dt_str}当天有{s1['MainCode']}只基金的{s1['PersonalCode']}名基金经理发生变动."
            elif len(pd1) > 0 and s2['MainCode'] >= 5:
                ret_str = f"{s2['InvestAdvisorAbbrName']}公司近3天有{s2['MainCode']}只基金的{s2['PersonalCode']}名基金经理发生变动."
            else:
                return None
            if len(ret_str) == 0:
                return None
            return pd.Series({'EventNote': ret_str})

        pdf_awardnote = pd.DataFrame(pdf2.groupby('InvestAdvisorCode').apply(func, cur_dt=cur_dt)).reset_index()

        if len(pdf_awardnote) > 0:
            pdf_result = pdf_awardnote.merge(fund_cat_pdf.drop_duplicates(["InvestAdvisorCode"]),
                                             on="InvestAdvisorCode",
                                             how="inner")
            pdf_result = pdf_result[pdf_result["EventNote"].notna()]
        else:
            pdf_result = pd.DataFrame()

        if len(pdf_result) > 0:
            pdf_result['EndDate'] = cur_dt
            pdf_result['PubDate'] = cur_dt
            pdf_result['EventTypeCode'] = 4
            pdf_result['EventType'] = '多只产品基金经理发生变更'
            result.append(pdf_result)

    result = pd.concat(result).reset_index(drop=True)
    result = result[['InvestAdvisorCode', 'InvestAdvisorName', 'EndDate', 'PubDate', 'EventTypeCode', 'EventType', 'EventNote']]

    return result


# 增强版：处理特殊情况
def process_penalties_enhanced(df):
    """
    增强版处罚记录处理，包含更多验证和格式化
    """
    # 复制数据
    df_processed = df.copy()

    # 预处理所有字段
    df_processed = preprocess_enhanced(df_processed)

    # 定义分组字段
    groupby_columns = ['InvestAdvisorCode', 'InvestAdvisorName', 'InvestAdvisorAbbrName', 'BeginDate', 'EventCode']

    # 确保分组字段存在
    available_groupby_columns = [col for col in groupby_columns if col in df_processed.columns]

    # 按指定字段分组并生成话术
    grouped_results = []

    for group_key, group_data in df_processed.groupby(available_groupby_columns):
        # 生成话术
        event_note = generate_enhanced_statement(group_data)

        # 创建结果行（使用分组的第一行数据）
        first_row = group_data.iloc[0]
        result_row = {
            'InvestAdvisorCode': first_row.get('InvestAdvisorCode'),
            'InvestAdvisorName': first_row.get('InvestAdvisorName'),
            'BeginDate': first_row.get('BeginDate'),
            'PubDate': first_row.get('PubDate'),
            'EventNote': event_note
        }

        grouped_results.append(result_row)

    result_df = pd.DataFrame(grouped_results)

    return result_df


def preprocess_enhanced(df):
    """
    增强版数据预处理
    """
    df_processed = df.copy()

    # 确保必要的字段存在，如果不存在则创建默认值
    required_columns = {
        'PenalTypeNew': '未知处罚',
        'IllegalType': '未知违规类型',
        'InvestAdvisorAbbrName': '未知基金公司'
    }

    for col, default_value in required_columns.items():
        if col not in df_processed.columns:
            df_processed[col] = default_value

    # 处理编码字段，确保为数值类型用于排序
    code_columns = ['PenalCode', 'IllegalCode']
    for col in code_columns:
        if col in df_processed.columns:
            # 将编码转换为数值，无法转换的设为最大值（排在最后）
            df_processed[col] = pd.to_numeric(df_processed[col], errors='coerce')
            df_processed[col] = df_processed[col].fillna(999999)
        else:
            # 如果编码字段不存在，创建默认编码（按出现顺序）
            df_processed[col] = range(1, len(df_processed) + 1)

    return df_processed


def format_date_to_chinese(date_obj):
    """
    将日期格式化为中文年月日格式
    例如：2023-12-31 -> "2023年12月31日"
    """
    if pd.isna(date_obj):
        return "未知日期"

    try:
        if isinstance(date_obj, str):
            dt = datetime.strptime(date_obj, '%Y-%m-%d')
        elif hasattr(date_obj, 'strftime'):
            dt = date_obj
        else:
            dt = pd.Timestamp(date_obj)

        # 去除前导零
        year = dt.year
        month = str(dt.month).lstrip('0')
        day = str(dt.day).lstrip('0')

        return f"{year}年{month}月{day}日"
    except:
        return str(date_obj)


def generate_enhanced_statement(group):
    """生成增强版话术 - 针对分组数据"""
    try:
        # 获取分组的第一行数据用于基本信息
        first_row = group.iloc[0]

        # 日期格式化
        date_info = format_date_to_chinese(first_row.get('BeginDate'))

        # 获取基本信息
        name = first_row.get('InvestAdvisorAbbrName', '未知基金公司')

        # 处理多条记录的情况 - 按处罚类型分组
        penalty_dict = {}

        # 按PenalCode和IllegalCode排序
        sorted_group = group.sort_values(['PenalCode', 'IllegalCode'])

        for _, row in sorted_group.iterrows():
            penalty = row.get('PenalTypeNew', '未知处罚')
            illegal = row.get('IllegalType', '未知违规类型')
            illegal_code = row.get('IllegalCode', 999999)

            # 按处罚类型分组，记录违规类型及其对应的编码
            if penalty not in penalty_dict:
                penalty_dict[penalty] = []

            # 添加违规类型和编码的元组
            penalty_dict[penalty].append((illegal_code, illegal))

            # 对每个处罚类型下的违规类型按IllegalCode排序并去重
        final_penalty_dict = {}
        for penalty, illegal_list in penalty_dict.items():
            # 按IllegalCode排序
            sorted_illegal_list = sorted(illegal_list, key=lambda x: x[0])
            # 去重（保持顺序）
            seen_illegals = set()
            unique_illegals = []
            for illegal_code, illegal in sorted_illegal_list:
                if illegal not in seen_illegals:
                    seen_illegals.add(illegal)
                    unique_illegals.append(illegal)
            final_penalty_dict[penalty] = unique_illegals

        # 构建话术
        if len(final_penalty_dict) == 1:
            # 单条记录（只有一个处罚类型）
            penalty, illegal_list = list(final_penalty_dict.items())[0]
            illegal_text = "；".join(illegal_list)
            statement = f"{date_info}{name}受到\"{penalty}\"处罚，违规类型为\"{illegal_text}\"。"
        else:
            # 多条记录（多个处罚类型）
            penalty_descriptions = []

            # 按PenalCode排序处罚类型
            penalty_codes = {}
            for penalty in final_penalty_dict.keys():
                # 找到该处罚类型对应的最小PenalCode
                penalty_code = sorted_group[sorted_group['PenalTypeNew'] == penalty]['PenalCode'].min()
                penalty_codes[penalty] = penalty_code

            # 按PenalCode排序处罚类型
            sorted_penalties = sorted(final_penalty_dict.keys(), key=lambda x: penalty_codes[x])

            for penalty in sorted_penalties:
                illegal_list = final_penalty_dict[penalty]
                illegal_text = "；".join(illegal_list)
                penalty_descriptions.append(f"\"{penalty}\"处罚，违规类型为\"{illegal_text}\"")

            # 拼接所有处罚描述
            penalties_text = "；受到".join(penalty_descriptions)
            statement = f"{date_info}{name}受到{penalties_text}。"

        return statement

    except Exception as e:
        print(f"生成话术错误，分组数据: {group.head(1).to_dict()}, 错误: {e}")
        return "生成话术时发生错误"


def shzq_company_event5():
    query = """
    select distinct b.InvestAdvisorCode,b.InvestAdvisorName,b.InvestAdvisorAbbrName,a.BeginDate,c.DM PenalCode,
    c.MS PenalTypeNew,e.MS IllegalType,e.DM IllegalCode,a.EventCode,a.InsertTime PubDate
    from MF_Violations a
    join MF_InvestAdvisorOutline b
    on a.PartyCode = b.InvestAdvisorCode
    join CT_SystemConst c
    on a.PenalTypeNew = c.DM and c.LB = 2475
    join MF_Violations_SE d
    on a.ID = d.ID and d.TypeCode = 2
    join CT_SystemConst e
    on d.`Code` = e.DM and e.LB = 2474
    where a.PartyType = 2  
    order by b.InvestAdvisorCode,a.BeginDate,a.EventCode,c.DM,e.DM
    """
    df = pd.read_sql(query, DbUtil.get_conn('jydb'))
    df['BeginDate'] = pd.to_datetime(df['BeginDate'])
    df['PubDate'] = pd.to_datetime(df['PubDate'])

    df = process_penalties_enhanced(df)
    df = df.rename(columns={'BeginDate': 'EndDate'})

    df['EventTypeCode'] = 5
    df['EventType'] = '公募基金管理人受到违规处罚'

    print(df)

    return df


def shzq_company_event():
    logger.info(f'shzq_company_event ------------------------------------------------')
    engine = DbUtil.get_engine('jydb')
    sql = """
    select distinct TradingDate from jydb.QT_TradingDayNew
    where TradingDate < CURDATE() and TradingDate >= DATE_SUB(CURDATE(),INTERVAL 2 year) AND SecuMarket = 83 AND IfTradingDay = 1
    order by TradingDate desc
    """
    trading_dates = pd.read_sql(sql, engine)

    df1 = shzq_company_event1(engine)
    df2 = shzq_company_event2(engine)
    df3 = shzq_company_event3(trading_dates, engine)
    df4 = shzq_company_event4(trading_dates, engine)
    df5 = shzq_company_event5()

    try:
        write_db(df1, 1)
        write_db(df2, 2)
        write_db(df3, 3)
        write_db(df4, 4)
        write_db(df5, 5)

    except Exception as e:
        logger.error(e)
        logger.error(traceback.format_exc())


if __name__ == '__main__':
    shzq_company_event()
