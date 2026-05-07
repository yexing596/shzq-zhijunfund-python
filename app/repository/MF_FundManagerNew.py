from app.utils import *
import pandas as pd
from datetime import datetime


def get_fund_pool(personal_id):
    try:
        query = """select mf.InnerCode, mf.AccessionDate BeginDate, mf.DimissionDate EndDate, 
        mf.Performance, mf.ManagementTime, se.ChiNameAbbr
        from MF_FundManagerNew mf inner join SecuMain se on mf.InnerCode = se.InnerCode
        where PersonalCode = %s and PostName = 1""" % personal_id
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_pool
    finally:
        pass


def get_funds_all():
    try:
        query = """select distinct MF.PersonalCode, MF.InnerCode, MF.AccessionDate, MF.DimissionDate, MF.Performance, 
        MF.ManagementTime, fi.company, fi.size, fi.company_code, frc.company_simple, ft.third_class_type first_class_type, fi.ChiNameAbbr
        from MF_FundManagerNew MF inner join zhijunfund.fund_information fi on MF.InnerCode = fi.InnerCode
        inner join zhijunfund.fund_rating_company frc on frc.company_code = fi.company_code
        inner join zhijunfund.fund_type_orig ft on ft.InnerCode = MF.InnerCode 
        where MF.PostName = 1;
        """
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_pool
    finally:
        pass


def get_funds_all_for_managers():
    try:
        query = """select distinct MF.PersonalCode manager_code, MF.Name manager_name, MF.InfoPublDate info_date,
        MF.InnerCode innercode, fi.SecuCode secucode, MF.AccessionDate accession_date, MF.DimissionDate dimission_date, 
        MF.PostName post_name
        from MF_FundManagerNew MF inner join zhijunfund.fund_information fi on MF.InnerCode = fi.InnerCode
        """
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_pool
    finally:
        pass


def get_priv_funds_all_for_managers():
    try:
        query = """
        (select DISTINCT b.personnel_code manager_code,a.`name` manager_name,c.inner_code innercode,
        a.start_date accession_date,a.end_date dimission_date from priv_fund.pf_fund_manager a
        join priv_fund.pf_manager_info b on a.personnel_id = b.personnel_id
        join priv_fund.pf_fund_info c on a.fund_id = c.fund_id)
        """
        fund_pool = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        return fund_pool
    finally:
        pass


def get_fund_and_manager():
    try:
        query = """select MF.PersonalCode, MF.InnerCode, se.SecuCode, MF.AccessionDate, 
        MF.DimissionDate 
        from MF_FundManagerNew MF inner join SecuMain se on MF.InnerCode = se.InnerCode
        where MF.DimissionDate is null and se.ListedState = 1 
        order by MF.InnerCode, MF.AccessionDate
        """
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fund_pool = fund_pool.drop_duplicates(subset=['InnerCode'])
        return fund_pool
    finally:
        pass


def change_personal(s_day):
    query = """select MF.PersonalCode, MF.InnerCode, se.SecuCode, MF.AccessionDate, MF.DimissionDate,MF.PostName ,MF.ManagementTime
            from MF_FundManagerNew MF inner join SecuMain se on MF.InnerCode = se.InnerCode
            where (MF.AccessionDate > '%s' or MF.DimissionDate > '%s') and se.ListedState = 1 and MF.PostName=1
            order by MF.InnerCode, MF.AccessionDate
            """ % (s_day, s_day)
    fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # ss = fund_pool.groupby(['InnerCode', 'SecuCode']).PersonalCode.count().reset_index()
    # ss = ss.query("PersonalCode > 0")
    return fund_pool

def personal_first_day(code):
    query = """select MF.PersonalCode, MF.InnerCode, se.SecuCode, MF.AccessionDate, MF.DimissionDate,MF.PostName,
            MF.DimissionDate ,MF.ManagementTime
            from MF_FundManagerNew MF inner join SecuMain se on MF.InnerCode = se.InnerCode
            where se.ListedState = 1 and MF.PostName=1 and MF.InnerCode = %s
            order by MF.AccessionDate
            """ % (code)
    fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # ss = fund_pool.groupby(['InnerCode', 'SecuCode']).PersonalCode.count().reset_index()
    # ss = ss.query("PersonalCode > 0")
    return fund_pool.AccessionDate.tolist()[0]

def get_basic_manager_information():
    query = """
        SELECT InnerCode, PersonalCode,	Name
        FROM MF_FundManagerNew
        where PostName = 1 and Incumbent = 1
        """
    basic_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return basic_info


def get_basic_manager_information_lfp(code):
    query = """
        SELECT InnerCode, PersonalCode,	Name
        FROM MF_FundManagerNew
        where PostName = 1 and Incumbent = 1 and InnerCode = %s
        """ % code
    basic_info = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return basic_info


def get_fund_managers(innercodes):
    query = """
        select InnerCode, PersonalCode, Name, AccessionDate, ManagementTime
        from MF_FundManagerNew
        where InnerCode in %s
        and PostName = 1
        and Incumbent = 1
        """ % (str(tuple(innercodes)).replace(',)', ')'))
    managers = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return managers

def read_active_periods(include_index=True, **kwargs):
    """
    Select all records of time periods, during which fund managers
    are managing (PostName=1) one or several funds (w/ or w/o index funds).
    Pass in optional kwarg (manager_list=[*PersonalCode*])
    to limit the search scope.
    """
    # Note: The result returned may include NaTs in ['DimissionDate']
    #      for funds that the manager is still taking charge of.

    if include_index:
        sub_1 = ''
    else:
        sub_1 = 'and ft.first_class_code not in (6)'

    if 'manager_list' in kwargs:
        sub_2 = 'and fm.PersonalCode in ' + \
                str(tuple(kwargs['manager_list'])).replace(',)', ')')
    else:
        sub_2 = ''

    query = """
            select distinct fm.InnerCode, fm.PersonalCode, fm.Name,
                            fm.AccessionDate, fm.DimissionDate, 
                            fm.Incumbent, ft.first_class_code,
                            ft.second_class_code, ft.third_class_type
            from MF_FundManagerNew fm
            inner join zhijunfund.fund_type_orig ft
            on fm.InnerCode=ft.InnerCode
            and fm.PostName=1
            %s
            %s
            """ % (sub_1, sub_2)

    data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    return data


def get_funds_managers(innercodes):
    today = pd.to_datetime(pd.datetime.now().strftime('%Y-%m-%d'))
    semester_end = today - pd.offsets.QuarterEnd(20) if today.is_quarter_end else today - pd.offsets.QuarterEnd(21)
    query = """
         select InnerCode, PersonalCode, AccessionDate, DimissionDate
         from MF_FundManagerNew
         where InnerCode in %s
         and DimissionDate >= '%s' or DimissionDate is NULL
         and PostName = 1
         """ % (str(tuple(innercodes)).replace(',)', ')'), semester_end)
    managers = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return managers


def get_funds_start_day(innercodes):
    query = """
         select InnerCode, AccessionDate
         from MF_FundManagerNew
         where InnerCode in %s
         and PostName = 1
         order by AccessionDate asc
         """ % (str(tuple(innercodes)).replace(',)', ')'))
    managers = pd.read_sql(query, DbUtil.get_conn('jydb'))
    managers = managers.drop_duplicates(subset=['InnerCode'])
    return managers


def get_funds_under_management(personal_id):
    try:
        query = """
        select InnerCode
        from MF_FundManagerNew
        where PersonalCode = %s and PostName = 1 and Incumbent = 1
        """ % personal_id
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_pool

    finally:
        pass


def get_manager_funds_all(manager_code):
    try:
        query = """
        select InnerCode, AccessionDate, DimissionDate
        from MF_FundManagerNew
        where PersonalCode = %s and PostName = 1
        """ % manager_code
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return fund_pool

    finally:
        pass


def get_funds_under_management_style_stock(personal_id):
    try:
        query = """
                select InnerCode
                from MF_FundManagerNew
                where PersonalCode = %s and PostName = 1 and Incumbent = 1
                """ % personal_id
        fund_pool = pd.read_sql(query, DbUtil.get_conn('jydb'))
        fundlist = fund_pool['InnerCode'].tolist()

        query = """
                select distinct InnerCode, EndDate, Style, Ratio
                from fund_style_squared_up
                where InnerCode in %s
                and EndDate >= '2020-06-30'
                """ % (str(tuple(fundlist)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if not data.empty:
            data = data.groupby('InnerCode').apply(lambda x: x[x['EndDate'] == x['EndDate'].max()]).reset_index(drop=True)
            data = data.groupby('InnerCode').apply(lambda x: x[x['Ratio'] == x['Ratio'].max()]).reset_index(drop=True)
            style = data['Style'].mode()[0]
        else:
            style = pd.DataFrame()
        return style

    finally:
        pass

def get_fund_current_managers(inner_codes):
    codes_str = ','.join(['\'' + str(code) + '\'' for code in inner_codes])
    query = f"""
            SELECT InnerCode, PersonalCode
            FROM MF_FundManagerNew 
            WHERE InnerCode in ({codes_str}) AND PostName = 1 AND Incumbent = 1
        """
    manager_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return manager_data


def get_management_period(innercodes):
    try:
        query = """
        select PersonalCode, InnerCode, AccessionDate, DimissionDate
        from MF_FundManagerNew
        where InnerCode in %s
        and PostName = 1 and Incumbent = 1
        """ % (str(tuple(innercodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data
    finally:
        pass


def get_index_fund(begin, end):
    try:
        query = """select MF1.InnerCode, MF1.PersonalCode, MF1.Name,
        MF1.AccessionDate as BeginDate,MF1.DimissionDate as EndDate
        from MF_FundManagerNew MF1 inner join MF_FundArchives MF 
        on MF1.InnerCode = MF.InnerCode where MF1.postname = 1 and 
        MF.Type in (2, 3, 4, 8) and MF.FundNature <> 2 and MF.InvestmentType in (7, 8);
        """
        data_get = pd.read_sql(query, DbUtil.get_conn('jydb'))

        #added this line to replace all nulls to be more specific. syl
        #note: original data type from pd.read_sql() is already pandas timestamp (datetime64)
        data_get['EndDate'] = data_get['EndDate'].fillna(pd.to_datetime(end))

        data_get = data_get[((data_get['EndDate'] >= begin) & (data_get['EndDate'] <= end)) |
                            ((data_get['BeginDate'] >= begin) & (data_get['BeginDate'] <= end))]
        data_get['BeginDate'] = data_get['BeginDate'].apply(lambda x: max(datetime.strptime(begin, '%Y-%m-%d'), x))
        data_get['EndDate'] = data_get['EndDate'].apply(lambda x: min(datetime.strptime(end, '%Y-%m-%d'), x))

        return data_get
    finally:
        pass

if __name__ == '__main__':
    dc = get_funds_under_management_style_stock(101002064)

    pass
