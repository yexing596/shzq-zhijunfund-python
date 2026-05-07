
import pandas as pd
from app.utils import *


def get_industry_1():
    query = '''
            SELECT SM.InnerCode StockInnerCode, LCEI.FirstIndustryName Industry
            FROM SecuMain SM
            JOIN LC_ExgIndustry LCEI 
            ON SM.CompanyCode = LCEI.CompanyCode
            WHERE SM.SecuCategory = 1
            AND LCEI.Standard = 38
            AND LCEI.CancelDate is NULL
            '''
    industry_data = pd.read_sql(query, DbUtil.get_conn('jydb'))

    # query = """
    #         SELECT HK.InnerCode StockInnerCode, HKEI2.IndustryCode
    #         FROM HK_SecuMain HK
    #         JOIN HK_ExgIndustry HKEI
    #         ON HK.CompanyCode = HKEI.CompanyCode
    #         JOIN HK_IndustryCategory HKEI2
    #         ON HKEI.IndustryNum = HKEI2.IndustryNum
    #         WHERE HKEI.Standard = 24
    #         AND HKEI.CancelDate is NULL
    #         """
    # industry_hk = pd.read_sql(query, jy_conn)
    # industry_hk['IndustryCode'] = industry_hk['IndustryCode'].apply(lambda x: x[:3]+'000')
    #
    # query = """
    #         SELECT HKEI2.IndustryName Industry, HKEI2.IndustryCode
    #         from HK_IndustryCategory HKEI2
    #         WHERE HKEI2.Standard = 24 and Classification = 1
    #         """
    # temp = pd.read_sql(query, jy_conn)
    query = """
        select HKSM.InnerCode StockInnerCode, HKEI2.FirstIndustryName Industry
        from HK_SecuMain HKSM join HK_ExgIndustry HKEI
        on HKSM.CompanyCode = HKEI.CompanyCode
        AND HKEI.CancelDate is NULL
        and HKEI.Standard = 38
        join CT_IndustryType HKEI2
        on HKEI.IndustryNum = HKEI2.IndustryNum
        and HKEI2.IfEffected = 1
        """
    industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # industry_hk = pd.merge(industry_hk, temp, on='IndustryCode', how='inner')
    query = """
                SELECT SM.InnerCode StockInnerCode, LCSE.FirstIndustryName as Industry
                FROM SecuMain SM
                JOIN LC_STIBExgIndustry LCSE
                ON SM.CompanyCode = LCSE.CompanyCode
                WHERE SM.ListedSector = 7
                AND LCSE.Standard = 38
                AND LCSE.CancelDate is NULL
                """
    kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    # kcshares_industry = kcshares_industry.rename(columns={'InnerCode': 'StockInnerCode'})
    industry_data = industry_data.append(industry_hk[['StockInnerCode', 'Industry']]).drop_duplicates(subset=['StockInnerCode'])
    return industry_data.append(kcshares_industry[['StockInnerCode', 'Industry']]).drop_duplicates(subset=['StockInnerCode'])


def get_industry_port_use(standard, inner_codes):

    if standard == 'bk':
        query = """SELECT SM.InnerCode, SC.MS Industry
                FROM SecuMain SM
                JOIN CT_SystemConst SC
                ON SM.ListedSector = SC.DM
                WHERE SC.LB = 207
                AND SM.SecuCategory = 1 and SM.InnerCode in %s
                """ % (str(tuple(inner_codes)).replace(',)', ')'))
        data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """SELECT InnerCode, '港股' Industry
                FROM HK_SecuMain where ListedState = 1 and InnerCode in %s
                """  % (str(tuple(inner_codes)).replace(',)', ')'))
        data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data1.append(data2)
    else:
        query = '''
                SELECT SM.InnerCode, LCEI.FirstIndustryName Industry
                FROM SecuMain SM
                JOIN LC_ExgIndustry LCEI 
                ON SM.CompanyCode = LCEI.CompanyCode
                WHERE SM.SecuCategory = 1
                AND LCEI.Standard = %s
                AND LCEI.CancelDate is NULL
                AND SM.InnerCode in %s
                ''' % (standard, str(tuple(inner_codes)).replace(',)', ')'))
        industry_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if standard == 24:
            query = """
                    SELECT HK.InnerCode, HKEI2.IndustryCode
                    FROM HK_SecuMain HK
                    JOIN HK_ExgIndustry HKEI 
                    ON HK.CompanyCode = HKEI.CompanyCode
                    JOIN HK_IndustryCategory HKEI2
                    ON HKEI.IndustryNum = HKEI2.IndustryNum
                    WHERE HKEI.Standard = %s
                    AND HKEI.CancelDate is NULL
                    AND HK.InnerCode in %s
                    """ % (standard, str(tuple(inner_codes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
            industry_hk['IndustryCode'] = industry_hk['IndustryCode'].apply(lambda x: x[:3]+'000')

            query = """
                    SELECT HKEI2.IndustryName Industry, HKEI2.IndustryCode
                    from HK_IndustryCategory HKEI2
                    WHERE HKEI2.Standard = %s and Classification = 1
                    """ % standard
            temp = pd.read_sql(query, DbUtil.get_conn('jydb'))

            industry_hk = pd.merge(industry_hk, temp, on='IndustryCode', how='inner')

            query = """
            SELECT SM.InnerCode, LCSE.FirstIndustryName as Industry
            FROM SecuMain SM
            JOIN LC_STIBExgIndustry LCSE
            ON SM.CompanyCode = LCSE.CompanyCode
            WHERE SM.ListedSector = 7
            AND LCSE.CancelDate is NULL
            AND LCSE.Standard = %s
            AND SM.InnerCode in %s
            """ % (standard, str(tuple(inner_codes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
        elif standard == 38:
            query = """
            SELECT SM.InnerCode, LCSE.FirstIndustryName as Industry
            FROM SecuMain SM
            JOIN LC_STIBExgIndustry LCSE
            ON SM.CompanyCode = LCSE.CompanyCode
            WHERE SM.ListedSector = 7
            AND LCSE.CancelDate is NULL
            AND LCSE.Standard = %s
            AND SM.InnerCode in %s
            """ % (standard, str(tuple(inner_codes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))

            query = """
            select HKSM.InnerCode, HKEI2.FirstIndustryName Industry
            from HK_SecuMain HKSM join HK_ExgIndustry HKEI
            on HKSM.CompanyCode = HKEI.CompanyCode
            AND HKEI.CancelDate is NULL
            and HKEI.Standard = %s
            join CT_IndustryType HKEI2
            on HKEI.IndustryNum = HKEI2.IndustryNum
            and HKEI2.IfEffected = 1
            and HKSM.InnerCode in %s
            """ % (standard, str(tuple(inner_codes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
        elif standard == 37:
            query = """
            SELECT SM.InnerCode, LCSE.FirstIndustryName as Industry
            FROM SecuMain SM
            JOIN LC_STIBExgIndustry LCSE
            ON SM.CompanyCode = LCSE.CompanyCode
            WHERE SM.ListedSector = 7
            AND LCSE.CancelDate is NULL
            AND LCSE.Standard = %s
            AND SM.InnerCode in %s
            """ % (standard, str(tuple(inner_codes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))

            query = """
            SELECT InnerCode, '其他-港股' as Industry
            FROM HK_SecuMain where InnerCode in %s
            """ % (str(tuple(inner_codes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
        else:
            query = """
            SELECT InnerCode, '其他-港股' as Industry
            FROM HK_SecuMain where ListedState = 1 
            and InnerCode in %s
            """ % (str(tuple(inner_codes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))

            query = """
            SELECT SM.InnerCode, '其他-科创板' as Industry
            FROM SecuMain SM WHERE SM.ListedSector = 7 
            and InnerCode in %s
            """ % (str(tuple(inner_codes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))

        industry_data = industry_data.append(industry_hk[['InnerCode', 'Industry']])
        industry_data = industry_data.append(kcshares_industry)
        return industry_data.drop_duplicates(subset=['InnerCode'])


def get_astock_industry_all(industry_standard):
    if industry_standard == 'zz':
        standard = 28
    elif industry_standard == 'zjh':
        standard = 22
    elif industry_standard  == 'zx':
        standard = 37
    else:            # industry_standard == 'sw'
        standard = 38
    query = """
    SELECT SM.InnerCode, LCEI.FirstIndustryName as Industry
    FROM SecuMain SM
    JOIN LC_ExgIndustry LCEI ON SM.CompanyCode = LCEI.CompanyCode
    WHERE SM.SecuCategory = 1
    AND LCEI.Standard = %s
    AND LCEI.CancelDate is NULL
    """ % standard
    ashares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return ashares_industry


def get_stock_name(code_list):
    try:
        if len(code_list) == 1:
            fund_list = "(" + str(code_list.loc[0]) + ")"
        else:
            fund_list = str(tuple(code_list))
        query = """select InnerCode StockInnerCode, SecuCode, SecuAbbr ChiNameAbbr 
        from SecuMain where InnerCode in %s""" % fund_list
        data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """select InnerCode StockInnerCode, SecuCode, SecuAbbr ChiNameAbbr 
        from HK_SecuMain where InnerCode in %s""" % fund_list
        data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data1.append(data2)
    finally:
        pass


def get_industry():
    query = '''
            SELECT SM.InnerCode StockInnerCode, LCEI.FirstIndustryName Industry, LCEI.FirstIndustryCode IndustryCode
            FROM SecuMain SM
            JOIN LC_ExgIndustry LCEI 
            ON SM.CompanyCode = LCEI.CompanyCode
            WHERE SM.SecuCategory = 1
            AND LCEI.Standard = 24
            AND LCEI.CancelDate is NULL
            '''
    industry_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
    return industry_data


def get_industry_port_use_zhijunfund(standard, innercodes):

    if standard == 'bk':
        query = """SELECT SM.InnerCode innercode, SC.MS sector
                FROM SecuMain SM
                JOIN CT_SystemConst SC
                ON SM.ListedSector = SC.DM
                WHERE SC.LB = 207
                AND SM.SecuCategory = 1 and SM.InnerCode in %s
                """ % (str(tuple(innercodes)).replace(',)', ')'))
        data1 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        query = """SELECT InnerCode innercode, '港股' sector
                FROM HK_SecuMain where ListedState = 1 and InnerCode in %s
                """ % (str(tuple(innercodes)).replace(',)', ')'))
        data2 = pd.read_sql(query, DbUtil.get_conn('jydb'))
        return data1.append(data2)
    else:
        query = '''
                SELECT SM.InnerCode innercode, LCEI.FirstIndustryName industry
                FROM SecuMain SM
                JOIN LC_ExgIndustry LCEI 
                ON SM.CompanyCode = LCEI.CompanyCode
                WHERE SM.SecuCategory = 1
                AND LCEI.Standard = %s
                AND LCEI.CancelDate is NULL
                AND SM.InnerCode in %s
                ''' % (str(standard), str(tuple(innercodes)).replace(',)', ')'))
        industry_data = pd.read_sql(query, DbUtil.get_conn('jydb'))
        if standard == 24:
            query = """
                    SELECT HK.InnerCode innercode, HKEI2.IndustryCode industry_code
                    FROM HK_SecuMain HK
                    JOIN HK_ExgIndustry HKEI 
                    ON HK.CompanyCode = HKEI.CompanyCode
                    JOIN HK_IndustryCategory HKEI2
                    ON HKEI.IndustryNum = HKEI2.IndustryNum
                    WHERE HKEI.Standard = %s
                    AND HKEI.CancelDate is NULL
                    AND HK.InnerCode in %s
                    """ % (str(standard), str(tuple(innercodes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
            industry_hk['industry_code'] = industry_hk['industry_code'].apply(lambda x: x[:3]+'000')

            query = """
                    SELECT HKEI2.IndustryName industry, HKEI2.IndustryCode industry_code
                    from HK_IndustryCategory HKEI2
                    WHERE HKEI2.Standard = %s and Classification = 1
                    """ % str(standard)
            temp = pd.read_sql(query, DbUtil.get_conn('jydb'))

            industry_hk = pd.merge(industry_hk, temp, on='industry_code', how='inner')

            query = """
            SELECT SM.InnerCode innercode, LCSE.FirstIndustryName as industry
            FROM SecuMain SM
            JOIN LC_STIBExgIndustry LCSE
            ON SM.CompanyCode = LCSE.CompanyCode
            WHERE SM.ListedSector = 7
            AND LCSE.Standard = %s
            AND SM.InnerCode in %s
            AND LCSE.CancelDate is NULL
            """ % (str(standard), str(tuple(innercodes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))
        elif standard == 38:
            query = """
            SELECT SM.InnerCode innercode, LCSE.FirstIndustryName as industry
            FROM SecuMain SM
            JOIN LC_STIBExgIndustry LCSE
            ON SM.CompanyCode = LCSE.CompanyCode
            WHERE SM.ListedSector = 7
            AND LCSE.CancelDate is NULL
            AND LCSE.Standard = %s
            AND SM.InnerCode in %s
            """ % (standard, str(tuple(innercodes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))

            query = """
            select HKSM.InnerCode innercode, HKEI2.FirstIndustryName industry
            from HK_SecuMain HKSM join HK_ExgIndustry HKEI
            on HKSM.CompanyCode = HKEI.CompanyCode
            AND HKEI.CancelDate is NULL
            and HKEI.Standard = %s
            join CT_IndustryType HKEI2
            on HKEI.IndustryNum = HKEI2.IndustryNum
            and HKEI2.IfEffected = 1
            and HKSM.InnerCode in %s
            """ % (standard, str(tuple(innercodes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
        elif standard == 37:
            query = """
                        SELECT SM.InnerCode innercode, LCSE.FirstIndustryName as industry
                        FROM SecuMain SM
                        JOIN LC_STIBExgIndustry LCSE
                        ON SM.CompanyCode = LCSE.CompanyCode
                        WHERE SM.ListedSector = 7
                        AND LCSE.CancelDate is NULL
                        AND LCSE.Standard = %s
                        AND SM.InnerCode in %s
                        """ % (standard, str(tuple(innercodes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))

            query = """
                        SELECT InnerCode innercode, '其他-港股' as industry
                        FROM HK_SecuMain where InnerCode in %s
                        """ % (str(tuple(innercodes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))
        else:
            query = """
                    SELECT InnerCode innercode, '其他-港股' as industry
                    FROM HK_SecuMain where ListedState = 1 
                    and InnerCode in %s
                    """ % (str(tuple(innercodes)).replace(',)', ')'))
            industry_hk = pd.read_sql(query, DbUtil.get_conn('jydb'))

            query = """
            SELECT SM.InnerCode innercode, '其他-科创板' as industry
            FROM SecuMain SM WHERE SM.ListedSector = 7 
            and InnerCode in %s
            """ % (str(tuple(innercodes)).replace(',)', ')'))
            kcshares_industry = pd.read_sql(query, DbUtil.get_conn('jydb'))

        industry_data = industry_data.append(industry_hk[['innercode', 'industry']])
        industry_data = industry_data.append(kcshares_industry)
        return industry_data.drop_duplicates(subset=['innercode'])

