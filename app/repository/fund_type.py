import pandas as pd
from app.utils import *


def get_fund_type():
    try:
        query = """select ft.innercode InnerCode, ft.secucode SecuCode, ft.listed_state ListedState, fi.StartDate, 
        fi.MainCode, fi.Duration, ft.first_class_type, ft.second_class_type, ft.third_class_type
        from fund_type_orig ft inner join fund_information fi on ft.innercode = fi.InnerCode
        """

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_one_fund_type(innercode):
    try:
        query =f"""select ft.innercode InnerCode, ft.secucode SecuCode, ft.listed_state ListedState, fi.StartDate, 
        fi.MainCode, fi.Duration, ft.first_class_type, ft.second_class_type, ft.third_class_type
        from fund_type_orig ft inner join fund_information fi on ft.innercode = fi.InnerCode
        where ft.innercode = {innercode}
        """

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass





def get_fund_type_jxj():
    try:
        query = """select ft.innercode InnerCode, fi.StartDate, ft.first_class_type, ft.secucode SecuCode, 
        fi.ChiNameAbbr, fi.MainCode, fi.Duration, ft.second_class_type, ft.third_class_type 
        from fund_type_orig ft inner join fund_information fi on ft.innercode = fi.InnerCode
        """

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_type_label():
    try:
        query = """select ft.InnerCode, ft.SecuCode, ft.first_class_type, 
        ft.second_class_type, fi.Duration, fi.size/100000000 size 
        from fund_type_orig ft inner join fund_information fi on ft.InnerCode = fi.InnerCode 
        where fi.ListedState in (1, 9)"""

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_indicators_label(indicator):
    table_name = 'mf_' + indicator + '_2'
    try:
        query = "select max(EndDate) as EndDate from %s" % table_name
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data['EndDate'].isnull().all():
            return pd.DataFrame()
        end_date = data['EndDate'].iloc[0]
        query = """select InnerCode, SecuCode, %s, %s, %s, rank_3, rank_6, rank_36,
        rank_all_num_3, rank_all_num_6, rank_all_num_36
        from %s where EndDate = '%s'
        """ % (indicator + '_3', indicator + '_6', indicator + '_36', table_name, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_portfolio_label():
    try:
        query = "select max(ReportDate) as ReportDate from fund_rating_portfolio_analysis"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data['ReportDate'].isnull().all():
            return pd.DataFrame()
        end_date = data['ReportDate'].iloc[0]
        query = """select InnerCode, SecuCode, stock_CRn, industry_CRn, holding_time, 
        industry_1, industry_2, industry_3, industry_in_NV_1, industry_in_NV_2, industry_in_NV_3
        from fund_rating_portfolio_analysis where ReportDate = '%s' and period = 0
        """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_portfolio_label_hold_time():
    try:
        query = "select max(ReportDate) as ReportDate from fund_rating_portfolio_analysis"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data['ReportDate'].isnull().all():
            return pd.DataFrame()
        end_date = data['ReportDate'].iloc[0]
        query = """select InnerCode, SecuCode,holding_time       
        from fund_rating_portfolio_analysis where ReportDate = '%s' and period = 1
        """ % end_date
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_fund_type_lfp(code):
    try:
        query = """select ft.InnerCode, ft.SecuCode, ft.ListedState, fi.StartDate, fi.Duration, 
        ft.first_class_type, ft.second_class_type 
        from fund_type_orig ft
        where ft.InnerCode=%s
        """ % code

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_first_class_fund_type(codes):
    try:
        query = """
        select innercode InnerCode, secucode SecuCode, first_class_type, second_class_type, third_class_type
        from fund_type_orig
        where InnerCode in %s
        """ % (str(tuple(codes)).replace(',)', ')'))
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = fund_type.drop_duplicates(subset=['InnerCode', 'first_class_type'], keep='first')
        return fund_type
    finally:
        pass


def get_first_class_fund_type_by_secucodes(codes):
    try:
        query = """
        select innercode InnerCode, secucode SecuCode, first_class_type, second_class_type, third_class_type
        from fund_type_orig
        where secucode in %s
        """ % (str(tuple(codes)).replace(',)', ')'))
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = fund_type.drop_duplicates(subset=['InnerCode', 'first_class_type'], keep='first')
        return fund_type
    finally:
        pass


def get_first_type_lfp():
    try:
        query = """
        select innercode InnerCode, secucode SecuCode, maincode MainCode, first_class_type, 
        second_class_type, third_class_type fund_type, listed_state ListedState
        from fund_type_orig
        """
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = fund_type.drop_duplicates(subset=['InnerCode', 'first_class_type'], keep='first')
        return fund_type
    finally:
        pass


def get_type_1_index_universe(type_name, date):
    # 获取一级分类在某一日中所对应的指数基金池
    #
    # 一级分类名type_name: str
    # 日期date: datetime object
    # return: list of InnerCode

    query = """
        SELECT DISTINCT fund_types.InnerCode, fund_types.SecuCode, fund_types.first_class_type,
        fund_info.StartDate, fund_info.ExpireDate, fund_types.ListedState
        FROM fund_type_orig AS fund_types 
        LEFT JOIN JYDB.MF_FundArchives AS fund_info 
        ON fund_types.InnerCode = fund_info.InnerCode
        WHERE(fund_types.first_class_type = '%(type_name)s' AND ListedState = 1 AND StartDate <= '%(end_date)s')
        OR(fund_types.first_class_type = '%(type_name)s' AND ListedState = 5 AND StartDate <= '%(end_date)s' AND
        ExpireDate >= '%(end_date)s')
        """ % {"type_name": type_name, "end_date": date}
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    result = list(data["InnerCode"].astype(str).unique())
    return result


def get_type_2_index_universe(type_name, date):
    # 获取二级分类在某一日中所对应的指数基金池
    #
    # 二级分类名type_name: str
    # 日期date: datetime object
    # return: list of InnerCode

    query = """
        SELECT DISTINCT fund_types.InnerCode, fund_types.SecuCode, fund_types.second_class_type,
        fund_info.StartDate, fund_info.ExpireDate, fund_types.ListedState
        FROM fund_type_orig AS fund_types 
        LEFT JOIN JYDB.MF_FundArchives AS fund_info 
        ON fund_types.InnerCode = fund_info.InnerCode
        WHERE(fund_types.second_class_type = '%(type_name)s' AND ListedState = 1 AND StartDate <= '%(end_date)s')
        OR(fund_types.second_class_type = '%(type_name)s' AND ListedState = 5 AND StartDate <= '%(end_date)s' AND
            ExpireDate >= '%(end_date)s')
        """ % {"type_name": type_name, "end_date": date}
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    result = list(data["InnerCode"].astype(str).unique())
    return result


def get_fund_type_by_updatetime(InnerCode):
    try:
        query = """
        select innercode InnerCode, secucode SecuCode, update_time, first_class_code, first_class_type,
        third_class_code, third_class_type
        from fund_type_orig
        where InnerCode = %s 
        limit 1
        """ % (InnerCode)
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_type
    finally:
        pass


def get_funds_by_fund_type(fund_type):
    try:
        query = """
        select InnerCode, SecuCode, MainCode, first_class_type
        from fund_type_orig
        where first_class_type = '%s'
        and ListedState = 1
        """ % (fund_type)
        funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        funds = funds.drop_duplicates(subset=['InnerCode', 'first_class_type'], keep='first')
        return funds
    finally:
        pass


# def get_class_a_code(code):
#     # 输入一个innercode 如果没有A类 则返回原code,否则返回secucode 最小的那个
#     try:
#         query = """
#                 select InnerCode, SecuCode, MainCode, first_class_type, ListedState from fund_type
#                  where MainCode = (select DISTINCT MainCode from fund_type where InnerCode = %s) and ListedState = 1
#         """ % code
#         df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     finally:
#         pass
#     df = df[~df.first_class_type.isin(['分级基金'])]
#     df = df.drop_duplicates()
#     df = df.sort_values(by='SecuCode')
#     code_lst = df.InnerCode.tolist()
#     if len(df) > 0:
#         return code_lst[0]
#     else:
#         return code


def get_class_a_code(code):
    # 输入一个innercode 如果没有A类 则返回原code,否则返回secucode 最小的那个
    try:
        query = """
            select InnerCode
            from fund_type_orig
            where InnerCode = (
                  select InnerCode from fund_information
                  where SecuCode = (
                    select MainCode from fund_information
                    where InnerCode = %s))
            """ % code
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        df = df.drop_duplicates()
        if len(df) > 0:
            return df.InnerCode.values[0]
        else:
            return code
        return df
    finally:
        pass


def get_fund_type_lfp_2(code):
    try:
        query = """select ft.InnerCode, ft.SecuCode, ft.ListedState,
        ft.first_class_type
        from fund_type_orig ft
        where ft.InnerCode=%s
        """ % code

        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.drop_duplicates()
        return data
    finally:
        pass

def get_class_fj_m_code(code):
    # 输入一个分级基金innercode 返回母基金的innercode
    try:
        query = """
        select innercode InnerCode, secucode SecuCode, maincode MainCode, first_class_type, listed_state ListedState 
        from fund_type_orig
        where maincode = (select DISTINCT maincode from fund_type_orig where innercode = %s) and listed_state = 1
        """ % code
        df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    finally:
        pass
    df = df[~df.first_class_type.isin(['分级基金'])]
    df = df.sort_values(by='SecuCode')
    code_lst = df.InnerCode.tolist()
    if len(df) > 0:
        return code_lst[0]
    else:
        return code


def get_funds_types(codes):

    query = """
    select secucode SecuCode, first_class_type, second_class_type, third_class_type
    from fund_type_orig
    where secucode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))
    funds_types = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return funds_types


def get_all_funds_type():
    query = """
    select secucode, first_class_type
    from fund_type_orig
    """
    funds_types = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds_types = funds_types.drop_duplicates(subset=['secucode', 'first_class_type'], keep='first')
    return funds_types


def get_fund_first_type():
    try:
        query = """
        select secucode, maincode, third_class_type fund_type, listed_state
        from fund_type_orig
        """
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = fund_type.drop_duplicates(subset=['secucode', 'fund_type'], keep='first')
        return fund_type
    finally:
        pass

def get_fund_third_type(code):
    query = f"""select third_class_type from fund_type_orig
               where innercode ={code}
            """
    fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_type


def get_first_class_fund_type_by_date(codes):
    try:
        query = """
        select innercode InnerCode, secucode SecuCode, first_class_type, second_class_type, third_class_type
        from fund_type_orig
        where InnerCode in %s
        """ % (str(tuple(codes)).replace(',)', ')'))
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        fund_type = fund_type.drop_duplicates(subset=['InnerCode', 'first_class_type'], keep='first')
        return fund_type
    finally:
        pass


def get_second_class_fund_type_by_date(second_class_types):
    try:
        query = """
        select  ft.secucode, fi.StartDate as start_date,ft.second_class_type
        from fund_type ft join fund_information fi on ft.secucode =fi.SecuCode
        and fi.StartDate is not  null
        and  ft.second_class_code in {}
        and ft.first_class_type not in ('货币型','已终止')
        """.format(str(tuple(second_class_types)).replace(',)', ')'))
        fund_type = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_type
    finally:
        pass