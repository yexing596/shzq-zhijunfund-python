import pandas as pd
from app.repository.fund_information import get_funds_with_type
from app.utils import *
from app.common.log import logger
import numpy as np

if __name__ == '__main__':
    funds = get_funds_with_type()
    funds = funds[funds['ListedState'] == 1]
    secucodes = funds['SecuCode'].tolist()
    query = """
    select min(end_date), secucode
    from mf_return
    where secucode in %s
    group by secucode
    """ % (str(tuple(secucodes)))
    df = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    df = df.rename(columns={'min(end_date)': 'end_date'})

    secucodes2 = df['secucode'].tolist()
    query = """
    select SecuCode secucode, StartDate start_date
    from fund_information
    where SecuCode in %s 
    """ % (str(tuple(secucodes2)))
    df2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    df = df.merge(df2, on='secucode', how='left')
    df['diff'] = df['end_date'] - df['start_date']
    test = df[df['diff'] > '10 days']
    # df['diff'] = df.apply(lambda x: (x['end_date'] - x['start_date']).days)

    test = pd.read_excel('/Users/yunongwu/Desktop/test.xlsx', dtype = {'SecuCode': str})
    query = """
    select secucode
    from mf_interval_return
    where end_date = '2022-03-14'
    and fund_type = '灵活配置混合基金'
    and interval_return_12 is not null
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    np.setdiff1d(data['secucode'].tolist(), test['SecuCode'].tolist())

    query = """
    select ft.InnerCode, ft.SecuCode, ft.ChiName, ft.ChiNameAbbr,ft.ListedState,ft.IssueState,ft.is_new,ft.StartDate,ft.size,
        ft.company_code as companyCode,ft.company,ft.manager,ft.MainCode,
        mi.interval_return_1, mi.interval_return_3, mi.interval_return_6, mi.interval_return_12, mi.interval_return_24, mi.interval_return_36,
        mi.interval_return_60, mi.rank_1, mi.rank_3, mi.rank_6, mi.rank_12, mi.rank_24, mi.rank_36, mi.rank_60, mi.rank_all_num_1, mi.rank_all_num_3,
        mi.rank_all_num_6, mi.rank_all_num_12, mi.rank_all_num_24, mi.rank_all_num_36, mi.rank_all_num_60, mi.fund_type, mi.update_time, mi.jsid,
        mi.interval_return_0,mi.rank_0, mi.rank_all_num_0,mi.interval_return_0p25 as intervalReturnWeek,mi.rank_0p25,mi.rank_all_num_0p25,mi.interval_return_all

        from fund_information ft left join (select  mi1.InnerCode, mi1.SecuCode, mi1.EndDate, mi1.interval_return_1, mi1.interval_return_3, mi1.interval_return_6, mi1.interval_return_12, mi1.interval_return_24, mi1.interval_return_36,
        mi1.interval_return_60, mi1.rank_1, mi1.rank_3, mi1.rank_6, mi1.rank_12, mi1.rank_24, mi1.rank_36, mi1.rank_60, mi1.rank_all_num_1, mi1.rank_all_num_3,
        mi1.rank_all_num_6, mi1.rank_all_num_12, mi1.rank_all_num_24, mi1.rank_all_num_36, mi1.rank_all_num_60, mi1.fund_type, mi1.update_time, mi1.jsid, mi1.interval_return_0, mi1.rank_0, mi1.rank_all_num_0,
        mi1.interval_return_0p25,mi1.rank_0p25,mi1.rank_all_num_0p25,mi1.interval_return_all from mf_interval_return_1 mi1 INNER JOIN (select
        max(EndDate) EndDate,InnerCode,SecuCode from mf_interval_return_1 GROUP BY InnerCode,SecuCode)
        mi2 on mi1.EndDate = mi2.EndDate and mi1.InnerCode = mi2.InnerCode)mi on mi.InnerCode = ft.InnerCode
    """

    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
    select PersonalCode from fund_manager_index
    where TradingDay = '2022-03-16'
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))


    query = """
    select PersonalCode from mfm_interval_return_1 where EndDate = '2022-03-16'
    and interval_return_12 is not null
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
    select manager_code
    from mfm_interval_return where end_date = '2022-03-16'
    and interval_return_12 is not null
    and manager_type = 101
    """
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    from functools import reduce
    indicator_list = ['interval_return', 'ex_interval_return',  'annual_return', 'ex_annual_return', 'alpha', 'beta',
                       'down_std', 'ex_down_std', 'kurtosis', 'ex_kurtosis', 'positive_ratio', 'ex_positive_ratio',
                       'skewness', 'ex_skewness', 'volatility', 'ex_volatility', 'information_ratio',
                       'maximum_drawdown', 'maximum_return', 'return_to_drawdown', 'sharpe', 'sortino',
                       'treynor', 'var']
    ind_list = []
    for indicator in indicator_list:
        logger.info(indicator)
        query = """
        select mi.secucode, fi.ChiNameAbbr, mi.%s_36
        from mf_%s mi 
        join fund_information fi 
        on mi.secucode = fi.secucode
        where mi.end_date = '2022-02-28'
        and mi.update_time > '2022-03-26 5:00:00'
        """ % (indicator, indicator)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        ind_list.append(data)
    result = reduce(lambda left, right: pd.merge(left, right, on=['secucode', 'ChiNameAbbr'], how='outer'), ind_list)
    # result['sharpe_12'] = (result['annual_return_12'] - 0.03)/result['volatility_12']
    # result['sharpe_36'] = (result['annual_return_36'] - 0.03) / result['volatility_36']
    # result['sortino_12'] = (result['annual_return_12'] - 0.03) / result['down_std_12']
    # result['sortino_36'] = (result['annual_return_36'] - 0.03) / result['down_std_36']
    # result['treynor_12'] = (result['annual_return_12'] - 0.03) / result['beta_12']
    # result['treynor_36'] = (result['annual_return_36'] - 0.03) / result['beta_36']
    # result['return_to_drawdown_12'] = result['annual_return_12']/ result['maximum_drawdown_12']
    # result['return_to_drawdown_36'] = result['annual_return_36'] / result['maximum_drawdown_36']
    result.to_excel('/Users/yunongwu/Desktop/POC/poc13.xlsx')
    import numpy as np
    data = pd.read_excel('/Users/yunongwu/Desktop/POC/2021.xlsx', dtype = {'secucode': str})
    cols = data.columns
    cols1 = cols[2:-1]
    cols2 = cols[3:-1]
    secucodes = data['secucode'].tolist()
    query = """
    select fi.secucode, fi.ChiNameAbbr, ft.third_class_type fund_type
    from fund_information fi
    join fund_type ft 
    on fi.secucode = ft.secucode
    where fi.secucode in %s
    """ % (str(tuple(secucodes)))
    names = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data = data.merge(names, on='secucode', how='left')
    data.loc[data['fund_type'].isin(['货币市场基金', '短期理财债券基金']), cols2] = np.nan
    data = data.drop(['end_date', 'fund_type'], axis=1)

    data = data[['secucode', 'ChiNameAbbr'] + cols1.tolist()]
    data.to_excel('/Users/yunongwu/Desktop/POC/20211.xlsx')

    secucodes = ['004400', '003526', '004401', '007555', '009703', '007556', '005296',
                 '005297', '003449', '008491', '008492', '539001', '002985', '008437',
                 '008438', '003073', '167504', '001296', '008686', '006696', '006393',
                 '003837', '008868', '006212', '006213', '001632', '001631', '002344']
    query = """
    select mr.secucode, fi.ChiNameAbbr, mr.end_date, mr.complexnv end_nv
    from mf_return mr
    left join fund_information fi
    on mr.secucode = fi.secucode
    where mr.end_date = '2021-12-31'
    and mr.secucode in %s
    """ % (str(tuple(secucodes)))
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select secucode, end_date start_date, complexnv start_nv
        from mf_return 
        where end_date = '2020-12-31'
        and secucode in %s
        """ % (str(tuple(secucodes)))
    data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data1 = data1.merge(data2, on='secucode', how='left')
    data1['year_return'] = data1['end_nv'] / data1['start_nv'] - 1
    data1.to_excel('/Users/yunongwu/Desktop/POC/value.xlsx')


    query = """
    select * from fund_stockdetail
    where secucode = '000001' and report_date = '2021-06-30' 
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data.to_excel('/Users/yunongwu/Desktop/stock_industry.xlsx')

    query = """
    select secucode, maincode, ChiNameABbr, startdate, orig_startdate, expire_date
    from fund_information
    where company_code = 42006
    and (expire_date > '2019-12-31' or expire_date is null)
    and startdate <= '2019-12-31'
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    code_list = data['secucode'].tolist()


    query = """
    select *
    from fund_hist_type
    where secucode in %s
    """ % (str(tuple(code_list)))
    data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data2 = data2[data2['start_date']<='2019-12-31']
    data2 = data2.sort_values(by=['secucode', 'start_date'])
    data2 = data2.drop_duplicates(subset=['secucode'], keep='last')
    data2 = data2[data2['first_class_code'] == 11]


    query = """
    select fi.SecuCode,a.size as `size`,c.rc3 from fund_information fi

        left join (select fz.secucode,fz.report_date,fz.size from fund_size fz inner join
        (select secucode,max(report_date) report_date from fund_size
        where report_date <= '2022-04-11' group by secucode) fz2
        on fz.secucode = fz2.secucode and fz.report_date = fz2.report_date
        group by fz.secucode,fz.report_date,fz.size) a on a.secucode = fi.SecuCode

        left join (select fht.secucode,fht.start_date,fht.third_class_type from fund_hist_type fht
        inner join (select secucode,max(start_date) start_date from fund_hist_type
        where start_date <= '2022-04-11' group by secucode) fht2
        on fht.secucode = fht2.secucode and fht.start_date = fht2.start_date
        group by fht.secucode,fht.start_date,fht.third_class_type
        ) b on b.secucode = fi.SecuCode

        left join (select mp.EndDate,mp.InnerCode,
        sum(CASE WHEN mp.StatisticInterval = 3 THEN mp.Rank_CompositeRating ELSE 0 END) as rc3
        FROM jywinnet.MFE_PubFundRatingRank mp inner join
        (select innerCode,max(EndDate) EndDate from jywinnet.MFE_PubFundRatingRank
        where EndDate <= '2022-04-11' and IfEffected = 1
        group by InnerCode) mp2
        on mp.InnerCode = mp2.InnerCode and mp.EndDate = mp2.EndDate
        where mp.IfEffected = 1
        GROUP BY mp.InnerCode, mp.EndDate) c on c.InnerCode = fi.InnerCode

        where fi.company_code = 41514
        and (fi.expire_date >= '2022-04-11'  or fi.expire_date is null)
        and fi.orig_startdate <= '2022-04-11'
        group by fi.SecuCode,a.size,c.rc3
    
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data['rc3'] = data['rc3'].fillna(0)
    df = data.groupby('rc3')['size'].sum().reset_index()

    query = """
            select mm.*, mk.rank_num, rank_all_num from (
            select mr.secucode, mr.end_date, mr.year, mr.yearly_return
            from mf_yearly_ret mr join fund_type_orig ft 
            on mr.secucode = ft.secucode
            join (select end_date, year from mf_yearly_ret where secucode = '%s' 
            and end_date <= '%s' order by end_date desc limit 8) dt 
            on mr.year = dt.year
            and ft.third_class_type = '%s') mm
            join mf_yearly_ret_ranking mk 
            on mm.secucode = mk.secucode
            and mm.year = mk.year
            """ % (fund_secucode, end_date, fund_type)
    yearly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
    select substring(mr.secucode, 1, 6) as secucode, mr.end_date, mr.year, mr.yearly_return
            from mf_yearly_ret mr join fund_type_orig ft 
            on mr.secucode = ft.secucode
            join (select end_date, year from mf_yearly_ret where secucode = '%s' 
            and end_date <= '%s' order by end_date desc limit 8) dt 
            on mr.year = dt.year
            and ft.third_class_type = '%s'
    """ % (fund_secucode, end_date, fund_type)
    yearly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select fund_code secucode, accession_date, dimission_date
        from manager_funds
        where fund_code = '%s'
        and manager_code = %s 
        and accession_date < '%s'
        and (dimission_date > '%s' or dimission_date is null)
        """ % (secuCode, personal_id, end_date, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
    select mr.secucode, mr.end_date, mr.year, mr.quarter, mr.quarterly_return
        from mf_quarterly_ret mr join fund_type_orig ft 
        on mr.secucode = ft.secucode
        join (select end_date, year, quarter from mf_quarterly_ret where secucode = '%s' 
        and end_date <= '%s' order by end_date desc limit 8) dt 
        on mr.year = dt.year
        and mr.quarter = dt.quarter
        and ft.third_class_type = '%s'
    """ % (fund_secucode, end_date, fund_type)
    yearly_ret = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))


    query = """
    select min(m.d) from (
        select TradingDate d from QT_TradingDayNew where TradingDate <= '{date}' and SecuMarket in (83, 90)
        and IfTradingDay = 1 order by TradingDate desc limit 3) m
    """.format(date=date)
    last_large_ret = pd.read_sql(query, DbUtil.get_conn('jydb'))

    query = """
    select fk.secucode, fi.MainCode maincode, fk.report_date, fk.stock_code
    from fund_keystock fk
    join fund_information fi 
    on fk.secucode = fi.SecuCode
    where fk.report_date = '2021-12-31'
    
    union 
    
    select qk.secucode, fi.MainCode maincode, qk.report_date, qk.stock_code
    from qdii_keystock qk 
    join fund_information fi 
    on qk.secucode = fi.SecuCode
    where qk.report_date = '2021-12-31'
    """

    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    data = data.drop_duplicates(subset=['maincode', 'report_date', 'stock_code'], keep='first')

    test = data[data['secucode']=='240002']
    codes = test['stock_code'].tolist()
    j = 0
    for code in codes:
        i = len(data[data['stock_code'] == code])
        j = j + i


    query = """
    select fi.ChiNameAbbr, mi.secucode, mi.interval_return_36, mi.rank_36, mi.rank_all_num_36
    from mf_interval_return mi left join fund_information fi 
    on mi.secucode = fi.secucode 
    where mi.end_date = '2022-05-26'
    and mi.fund_type = '普通股票基金'
    and mi.rank_36 is not null
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select fi.ChiNameAbbr, mi.secucode, mi.interval_return_12, mi.rank_12, mi.rank_all_num_12
        from mf_interval_return mi left join fund_information fi 
        on mi.secucode = fi.secucode 
        where mi.end_date = '2022-05-26'
        and mi.fund_type = '灵活配置混合基金'
        and mi.rank_12 is not null
        """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))


    query = """
    select mr.end_date, mr.year, mr.month, mr.monthly_return, mk.rank_num, mk.rank_all_num, mk.fund_type
    from mf_monthly_ret mr
    left join mf_monthly_ret_ranking mk
    on mr.secucode = mk.secucode
    and mr.year = mk.year
    and mr.month = mk.month
    where mr.secucode = '110011' and mr.end_date <= '2022-05-26'
    order by mr.end_date desc limit 10
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
    select fi.secucode, fc.LastInnerCode, fc.StartDate, fi.chinameabbr
    from fund_change fc 
    join fund_information fi
    where fc.LastInnerCode = fi.InnerCode
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select fi.secucode, fc.StartDate, fc.LastInnerCode, fi.chinameabbr new_name
        from fund_change fc 
        join fund_information fi
        where fc.InnerCode = fi.InnerCode
        """
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    secucodes = data['secucode'].tolist()

    def get_fund_hist_types(secucodes):
        try:
            query = """
            select secucode, start_date, third_class_type 
            from fund_hist_type
            where secucode in %s
            and first_class_code != 18
            """ % (str(tuple(secucodes)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            return data
        finally:
            pass

    fund_types = get_fund_hist_types(secucodes)

    data = data.sort_values(by='StartDate')
    fund_types = fund_types.sort_values(by='start_date')
    data = pd.merge_asof(data, fund_types, by='secucode',
                         left_on='StartDate', right_on='start_date', direction='backward')

    secucodes1 = data1['secucode'].tolist()
    fund_types1 = get_fund_hist_types(secucodes1)

    data1 = data1.sort_values(by='StartDate')
    fund_types1 = fund_types1.sort_values(by='start_date')
    data1 = pd.merge_asof(data1, fund_types1, by='secucode',
                         left_on='StartDate', right_on='start_date', direction='backward')

    data1 = data1.rename(columns={'secucode': 'new_code',
                                  'chinameabbr': 'new_name',
                                  'third_class_type': 'new_type'})

    new_data = data.merge(data1[['new_code', 'new_name', 'new_type', 'LastInnerCode']],
               on='LastInnerCode', how='left')


    def get_fund_hist_types_by_innercodes(innercodes):
        try:
            query = """
            select innercode, start_date, third_class_type 
            from fund_hist_type
            where innercode in %s
            and first_class_code != 18
            """ % (str(tuple(innercodes)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
            return data
        finally:
            pass


    def get_fund_change_info():
        query = """
            select fc.LastInnerCode innercode, fc.StartDate change_date
            from fund_change fc 
            join fund_information fi
            where fc.LastInnerCode = fi.InnerCode
            """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data


    query="""
    select secucode
    from mf_interval_return
    where end_date = '2022-06-24'
    and interval_return_12 is not null    
    and fund_type = '灵活配置混合基金'
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    codes1 = data['secucode'].tolist()
    query = """
        select secucode
        from mf_sharpe
        where end_date = '2022-06-24'
        and sharpe_12 is not null    
        and fund_type = '灵活配置混合基金'
        """
    data2 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    codes2 = data2['secucode'].tolist()
    np.setdiff1d(codes1, codes2)

    query = """
    select * from mf_interval_return
    where end_date = '2022-06-30'
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    data.to_excel('/Users/yunongwu/Desktop/基金区间收益率.xlsx')

    query = """
    select SecuCode from mf_return where end_date = '2022-08-04'
    """
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    query = """
        select SecuCode from mf_return where end_date = '2022-08-12'
        """
    data1 = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
