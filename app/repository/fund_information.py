import pandas as pd
from app.utils import *


def get_main_code():
    try:
        query = "select InnerCode, SecuCode, MainCode, Duration from fund_information;"
        code_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return code_data
    finally:
        pass

def get_all_funds():
    #不考虑listed_state为3，5的基金
    query = f""" 
        SELECT fi.InnerCode, fi.SecuCode, fi.MainCode, fi.ChiNameAbbr, fi.StartDate, fi.ListedState, ft.first_class_type, ft.second_class_type,
        ft.third_class_type
        FROM fund_information fi
        LEFT JOIN fund_type_orig ft ON fi.InnerCode = ft.InnerCode
        WHERE fi.ListedState in (1,9)"""
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_fund_type(inner_codes):
    query = """
    select innercode InnerCode, first_class_type, second_class_type, third_class_type
    from fund_type_orig
    where innercode in %s   
    """ % (str(tuple(inner_codes)).replace(',)', ')'))
    fund_types = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_types = fund_types.drop_duplicates(subset=['InnerCode'], keep='first')

    return fund_types


def get_fund_type_by_codes(codes):
    query = """
    select SecuCode, first_class_type FundType
    from fund_type_orig
    where SecuCode in %s   
    """ % (str(tuple(codes)).replace(',)', ')'))
    fund_types = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_types = fund_types.drop_duplicates(subset=['SecuCode'], keep='first')

    return fund_types


def get_first_fund_start_date(innercodes):
    query = """
    select InnerCode, StartDate
    from fund_information
    where InnerCode in %s    
    """ % (str(tuple(innercodes)).replace(',)', ')'))
    start_dates = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    start_dates = start_dates.sort_values(by='StartDate')

    return start_dates

def get_first_fund_start_date_secucode(secucodes):
    query = """
    select SecuCode, StartDate
    from fund_information
    where SecuCode in %s    
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    start_dates = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    start_dates = start_dates.sort_values(by='StartDate')

    return start_dates

def get_fund_chinames_by_codes(codes):
    query = """
    select SecuCode, ChiNameAbbr SecuAbbr
    from fund_information
    where SecuCode in %s   
    """ % (str(tuple(codes)).replace(',)', ')'))
    fund_types = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    fund_types = fund_types.drop_duplicates(subset=['SecuCode'], keep='first')

    return fund_types


def get_listed_date(codes):
    """
    获取N个资产里最后一个上市的资产的上市日期

    Parameters
    ----------
    codes : list
        资产证券代码
    asset_type : str
        资产类型

    Returns
    -------
    max_listeddate : datetime
        N个资产里最后一个上市的资产的上市日期

    """

    query = """
    select SecuCode, StartDate, expire_date
    from fund_information
    where SecuCode in %s
    """ % (str(tuple(codes)).replace(',)', ')'))

    listeddate = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    listeddate = listeddate.sort_values(by='SecuCode')

    return listeddate


def get_max_listed_date(codes):
    """
    获取N个资产里最后一个上市的资产的上市日期

    Parameters
    ----------
    codes : list
        资产证券代码
    asset_type : str
        资产类型

    Returns
    -------
    max_listeddate : datetime
        N个资产里最后一个上市的资产的上市日期

    """
    query = """
    SELECT max(StartDate) StartDate
    FROM fund_information
    WHERE SecuCode in %s

    """ % (str(tuple(codes)).replace(',)', ')'))

    max_listeddate = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if max_listeddate.empty:
        return None
    max_listeddate = max_listeddate.StartDate.tolist()[0]

    return max_listeddate


def get_inner_code_portfolio_use(fund_codes):
    try:
        if len(fund_codes) == 1:
            fund_list = '(' + str(fund_codes[0]) + ')'
        else:
            fund_list = str(tuple(fund_codes))
        query = """select fi1.InnerCode, fi2.InnerCode temp_code from fund_information fi2
        inner join fund_information fi1 on fi1.SecuCode = fi2.MainCode 
        where fi2.InnerCode in %s""" % fund_list
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_stock_ratio(fund):
    try:
        query = "select InnerCode, stock_ratio, bond_ratio from fund_information where InnerCode = %s;" % fund
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_main_code_lfp():
    try:
        query = "select InnerCode, SecuCode, MainCode,ChiName from fund_information"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_size_lfp():
    try:
        query = "select InnerCode, SecuCode, MainCode, ListedState,Duration, size from fund_information;"
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_innercodes(fund_secucodes):
    try:
        query = """
        select InnerCode, SecuCode, ChiNameAbbr SecuAbbr, StartDate start_date
        from fund_information
        where SecuCode in %s
        """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_secucodes(fund_innercodes):
    try:
        query = """
        select InnerCode, SecuCode, MainCode, ChiNameAbbr SecuAbbr, Duration, StartDate, fund_num
        from fund_information
        where InnerCode in %s
        """ % (str(tuple(fund_innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_start_date_priv_old(fund_innercode):
    try:
        query = """
        select innercode, min(end_date) start_date
        from pf_weekly_ret where innercode = %s
        """ % (fund_innercode)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


def get_fund_start_date_priv(fund_innercode):
    try:
        query = """
        select inner_code innercode, inception_date start_date
        from pf_fund_info where inner_code = %s
        """ % (fund_innercode)
        data = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return data
    finally:
        pass


def get_institution_ratio():
    try:
        query = """
        select InnerCode, SecuCode, InstitutionHoldRatio, IndividualHoldRatio
        from fund_information
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_manager():
    try:
        query = """
        select InnerCode, SecuCode, manager
        from fund_information
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_by_company():
    query = """
    select InnerCode, SecuCode, ChiNameAbbr, MainCode,size,company_code,company, manager
    from zhijunfund.fund_information
    """

    funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return funds_by_company

def get_fund_company(code):
    query = """
    select InnerCode,company_code,company
    from zhijunfund.fund_information
    where InnerCode = %s
    """%code
    funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return funds_by_company


def get_funds_by_one_company(company_name):
    query = """
    select InnerCode, SecuCode, ChiNameAbbr, MainCode, Duration, size, ListedState
    from fund_information
    where company = '%s'
    """ % (company_name)

    funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return funds_by_company


def get_listed_funds():
    query = """
        select InnerCode, SecuCode, company, ChiNameAbbr, MainCode, Duration
        from fund_information
        where ListedState in (1, 9)
        """

    funds_by_company = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    return funds_by_company


def get_fund_size(innercodes):
    query = """
    select InnerCode, size/100000000 NV
    from zhijunfund.fund_information
    where InnerCode in %s
    """ % (str(tuple(innercodes)).replace(',)', ')'))

    fund_size = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_size


def get_fund_size_by_codes(secucodes):
    query = """
    select SecuCode, size
    from zhijunfund.fund_information
    where SecuCode in %s
    """ % (str(tuple(secucodes)).replace(',)', ')'))

    fund_size = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return fund_size


def get_main_innercode(innercode):
    query = """
    select
    InnerCode
    from fund_information
    where
    SecuCode = (
        select main_secucode from fund_information
    where InnerCode = %s)
    """ % (innercode)
    main_innercode = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if not main_innercode.empty:
        main_innercode = main_innercode['InnerCode'].iloc[0]
    else:
        main_innercode = innercode
    return main_innercode


def get_all_hist_funds():
    query = """
    select InnerCode innercode, SecuCode secucode, MainCode maincode, ListedState listed_state, 
    StartDate start_date, main_secucode
    from fund_information
    """

    all_funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return all_funds


def get_funds_with_type():
    query = """
    SELECT FI.SecuCode, FI.InnerCode, FT.third_class_type, FI.MainCode, FT.first_class_code,
    FI.StartDate, FI.ListedState
    FROM fund_information FI
    LEFT JOIN fund_type_orig FT
    ON FI.SecuCode = FT.secucode
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds[~funds['SecuCode'].isnull()]
    return funds


def get_funds_with_type_by_codes(fund_secucodes):
    query = """
    SELECT FI.SecuCode, FI.InnerCode, FT.third_class_type, FI.MainCode, FT.first_class_code,
    FI.StartDate, FI.ListedState
    FROM fund_information FI
    LEFT JOIN fund_type_orig FT
    ON FI.SecuCode = FT.secucode
    WHERE FI.SecuCode in %s
    """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds[~funds['SecuCode'].isnull()]
    return funds


# def get_non_monetary_funds_by_codes(fund_secucodes):
#     query = """
#     SELECT FI.SecuCode secucode, FI.InnerCode innercode, FI.MainCode maincode,
#     FI.StartDate start_date, FI.ListedState listed_state
#     FROM fund_information FI
#     LEFT JOIN fund_type FT
#     ON FI.SecuCode = FT.secucode
#     WHERE FT.third_class_type not in ('货币市场基金', '短期理财债券基金')
#     and FI.SecuCode in %s
#     """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
#     funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     funds = funds[~funds['secucode'].isnull()]
#     return funds


# def get_non_monetary_funds():
#     query = """
#     SELECT FI.SecuCode secucode, FI.InnerCode innercode, FI.MainCode maincode,
#     FI.StartDate start_date, FI.ListedState listed_state
#     FROM fund_information FI
#     LEFT JOIN fund_type FT
#     ON FI.SecuCode = FT.secucode
#     WHERE FT.third_class_type not in ('货币市场基金', '短期理财债券基金')
#     """
#     funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#     funds = funds[~funds['secucode'].isnull()]
#     return funds


def fund_pool_rank(sday):
    try:
        query = """
        select fi.SecuCode secucode, fi.InnerCode innercode, ft.first_class_type, ft.second_class_type, 
        ft.third_class_type, ft.first_class_code, ft.second_class_code, ft.third_class_code, fi.StartDate start_date
        from fund_information fi 
        join fund_type_orig ft 
        on fi.SecuCode = ft.secucode
        where fi.ListedState in (1, 9)
        and fi.StartDate < '%s'
        -- and fi.SecuCode in ("011335")
        -- and fi.SecuCode in ("011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
        -- and fi.SecuCode in ("018687","011696","012791","005962","000907","018107","018108","016146","970194","016737","014301","540007","540009","206012","003003","320002","000988","002379","160644")
        """ % sday
        fund_info_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return fund_info_data
    finally:
        pass


def get_main_secucode(secucode):
    query = """
    select SecuCode secucode from
    fund_information where SecuCode = 
    (select Maincode from fund_information
    where SecuCode = '%s')
    """ % (secucode)
    main_secucode = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if not main_secucode.empty:
        main_secucode = main_secucode['secucode'].iloc[0]
    else:
        main_secucode = secucode
    return main_secucode


def get_monetary_funds_by_codes(fund_secucodes):
    query = """
    SELECT FI.SecuCode secucode, FI.InnerCode innercode, FI.MainCode maincode, FI.StartDate start_date, FI.ListedState listed_state
    FROM fund_information FI
    LEFT JOIN fund_type_orig FT
    ON FI.SecuCode = FT.secucode
    WHERE FT.third_class_type in ('货币市场基金', '短期理财债券基金')
    and FI.SecuCode in %s
    """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds[~funds['secucode'].isnull()]
    return funds


def get_non_monetary_funds_by_codes(fund_secucodes):
    query = """
    SELECT FI.SecuCode secucode, FI.InnerCode innercode, FI.MainCode maincode, FI.StartDate start_date, FI.ListedState listed_state
    FROM fund_information FI
    LEFT JOIN fund_type_orig FT
    ON FI.SecuCode = FT.secucode
    WHERE FT.third_class_type not in ('货币市场基金', '短期理财债券基金')
    and FI.SecuCode in %s
    """ % (str(tuple(fund_secucodes)).replace(',)', ')'))
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds[~funds['secucode'].isnull()]
    return funds


def get_non_monetary_funds():
    query = """
    SELECT FI.SecuCode secucode, FI.InnerCode innercode, FI.MainCode maincode, FI.StartDate start_date, FI.ListedState listed_state
    FROM fund_information FI
    LEFT JOIN fund_type_orig FT
    ON FI.SecuCode = FT.secucode
    WHERE FT.third_class_type not in ('货币市场基金', '短期理财债券基金')
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds[~funds['secucode'].isnull()]
    return funds


def get_monetary_funds():
    query = """
    SELECT FI.SecuCode secucode, FI.InnerCode innercode, FI.MainCode maincode, FI.StartDate start_date, FI.ListedState listed_state
    FROM fund_information FI
    LEFT JOIN fund_type_orig FT
    ON FI.SecuCode = FT.secucode
    WHERE FT.third_class_type in ('货币市场基金', '短期理财债券基金')
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    funds = funds[~funds['secucode'].isnull()]
    return funds


def get_fund_info_by_innercodes(innercodes):
    query = """
    select InnerCode innercode, SecuCode secucode, MainCode maincode, ListedState listed_state
    from fund_information
    where InnerCode in %s
    """ % (str(tuple(innercodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_good_fund_info(innercodes):
    try:
        query = """
        select InnerCode, SecuCode, MainCode, ChiName
        from fund_information
        where InnerCode in %s 
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_duration_and_ratio_info():
    try:
        query = """
        select SecuCode, InnerCode, Duration duration, InstitutionHoldRatio institution_ratio, 
        IndividualHoldRatio individual_ratio
        from fund_information
        where ListedState in (1, 9)
        """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_expire_dates(secucodes):
    try:
        query = """
        select SecuCode, MainCode, StartDate, expire_date, orig_startdate
        from fund_information
        where SecuCode in %s 
        """ % (str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_secucode_start_date(secucode):
    query = """
    SELECT SecuCode secucode, StartDate start_date
    FROM fund_information  where SecuCode = '{}' 
    """.format(secucode)
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return funds


def get_secucode_not_hit_secucode():
    query = """
    SELECT SecuCode secucode
    FROM fund_information  where SecuCode not in (SELECT secucode
    FROM fund_his_secucode )
    and expire_date >= '2019-01-02'
    or expire_date is null
    """
    funds = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return funds


def get_fund_issue_states(secucodes):
    query = """
    select SecuCode, IssueState
    from fund_information
    where SecuCode in %s
    """ % (str(tuple(secucodes)).replace(',)', ')'))
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_fund_all_expire_date():
    query = """
    select SecuCode secucode, main_secucode,innercode
    from fund_information
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data