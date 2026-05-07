import pandas as pd
from app.utils import *


def get_index_close_price(index_code, start_date, end_date):
    query = """
    SELECT index_code code, end_date TradingDay, close
    FROM index_daily_quote
    WHERE index_code = '%s'
    AND end_date >= '%s'
    AND end_date <= '%s'
    """ % (index_code, start_date, end_date)

    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    index_price_period = index_price_period.sort_values(by='TradingDay')
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    index_price_period['close'] = index_price_period['close'].astype('float')

    return index_price_period


def get_index_historical_return(index_codes, start, end):
    """
    获取指数的历史收益率数据

    Parameters
    ----------
    index_codes : list
        指数证券代码
    start : str或datetime
        起始日期
    end : str或datetime
        结束日期

    Returns
    -------
    index_codes : dataframe
        指数收益率

    """

    query = """
    SELECT index_code SecuCode, end_date TradingDay, growth_rate log_return
    FROM index_daily_quote
    WHERE index_code in %s        
    AND end_date >= '%s'
    AND end_date <= '%s'
    """ % (str(tuple(index_codes)).replace(',)', ')'), start, end)

    index_codes = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

    index_codes = index_codes.sort_values(by=['SecuCode', 'TradingDay'])
    index_codes['log_return'] = index_codes['log_return'].astype('float')

    return index_codes


def get_index_close_lfp(index_code):
    query = """
    SELECT index_code, end_date TradingDay, close
    FROM index_daily_quote
    WHERE index_code = '%s'
    """ % index_code

    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_price_period = index_price_period.sort_values(by='TradingDay')
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    index_price_period['close'] = index_price_period['close'].astype('float')
    return index_price_period


def get_industry_returns_by_code(code, start_date):
    query = f"""
        SELECT end_date date, growth_rate
        FROM index_daily_quote
        WHERE index_code = '{code}'
        AND end_date >= '{start_date}'
        """
    industry_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return industry_returns


def get_industry_returns_by_codes(secucodes, start_date):
    # 取指数收益率
    codes_str = ','.join(['\'' + str(code) + '\'' for code in secucodes])
    query = f"""
        SELECT index_code code, end_date date, growth_rate
        FROM index_daily_quote
        WHERE index_code in ({codes_str})
        AND end_date <= '{start_date}' 
        """
    industry_returns = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return industry_returns


def get_index_price_from_daily_quote(index_code, start_date, end_date):
    query = """
    SELECT end_date, close
    FROM index_daily_quote
    WHERE index_code = '{index_code}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    union
    SELECT end_date, close
    FROM shzq_index_daily_quote
    WHERE index_code = '{index_code}'
    AND end_date >= '{start_date}'
    AND end_date <= '{end_date}'
    order by end_date asc
    """.format(index_code=index_code, start_date=start_date,
               end_date=end_date)
    index_price_period = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    index_price_period = index_price_period.reset_index(level=0, drop=True)
    return index_price_period


def get_index_data(code, begin, end):
    """
    提取特定指数的行情
    """
    try:
        query = """
            select q.close ClosePrice, q.end_date TradingDay, q.preclose PrevClosePrice 
            from index_daily_quote q where q.index_code='%s' and q.end_date<='%s' and q.end_date>='%s'
            """ % (code, end, begin)
        index_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        index_data['rf'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
        index_data = index_data[['TradingDay', 'rf']]

        return index_data
    finally:
        pass


def get_index_last_price(index_codes):
    try:
        query = """
        select idq.end_date, idq.index_code, idq.close, idq.growth, 100 * idq.growth_rate growth_rate
        from index_daily_quote idq
        inner join 
        (
        select max(end_date) end_date, index_code
        from index_daily_quote
        where index_code in %s
        group by index_code) d
        where idq.index_code = d.index_code
        and idq.end_date = d.end_date
        
        """ % (str(tuple(index_codes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_indexes_data(index_codes, begin, end):
    """
    提取特定指数的行情
    """
    try:
        query = """
            select q.index_code SecuCode, q.close ClosePrice, q.end_date TradingDay, q.preclose PrevClosePrice 
            from index_daily_quote q where q.index_code in %s and q.end_date<='%s' and q.end_date>='%s'
            """ % (str(tuple(index_codes)).replace(',)', ')'), end, begin)
        index_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # index_data['rf'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
        # index_data = index_data[['TradingDay', 'rf']]

        return index_data
    finally:
        pass


def get_min_index_date_by_updatetime(index_code, date):
    try:
        query = """
        select min(end_date) end_date
        from index_daily_quote
        where index_code = '%s'
        and update_time > '%s'
        """ % (index_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data[data['end_date'].notnull()]
        return data
    finally:
        pass


def get_max_index_ret_updatetime(index_code, table_name):
    query = """
    select end_date, update_time
    from %s
    where update_time = (
    select max(update_time)
    from %s
    where index_code = '%s')
    and index_code = '%s'
    order by end_date desc
    limit 1
    """ % (table_name, table_name, index_code, index_code)
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_time = max_time[max_time['update_time'].notnull()]
    if not max_time.empty:
        max_updatetime = max_time['update_time'].iloc[0]
        end_date = max_time['end_date'].iloc[0]
    else:
        max_updatetime = None
        end_date = None
    return max_updatetime, end_date


def get_index_ret_by_code(index_code):
    query = """
    select index_code, end_date, LOG(growth_rate + 1) index_log_return
    from index_daily_quote
    where index_code = '%s'
    order by end_date
    """ % (index_code)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if data.empty:
        query = """
        select index_code, end_date, LOG(growth_rate + 1) index_log_return
        from shzq_index_daily_quote
        where index_code = '%s'
        order by end_date
        """ % (index_code)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


def get_index_ret(index_code, date):
    try:
        query = """
        select index_code, end_date, LOG(growth_rate + 1) index_log_return
        from index_daily_quote
        where index_code = '%s'
        and end_date >= '%s'
        """ % (index_code, date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_index_growth_rate_by_period(index_code, start_date, end_date):
    try:
        query = """
        select index_code, end_date, LOG(growth_rate + 1) index_log_return
        from index_daily_quote
        where index_code = '%s'
        and end_date >= '%s'
        and end_date <= '%s'
        order by end_date
        """ % (index_code, start_date, end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def calculate_index_return_by_period(index_code, start_date, end_date):
    try:
        query = """
        select i.end_date, i.close
        from index_daily_quote i join (
        select max(end_date) end_date
        from index_daily_quote
        where index_code = '{index_code}'
        and end_date < '{start_date}') d 
        on i.end_date = d.end_date
        where i.index_code = '{index_code}'
       
        union 
         
        select i.end_date, i.close
        from index_daily_quote i join (
        select max(end_date) end_date
        from index_daily_quote
        where index_code = '{index_code}'
        and end_date <= '{end_date}') d 
        on i.end_date = d.end_date
        where i.index_code = '{index_code}'
        """.format(index_code=index_code, start_date=start_date, end_date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        index_return = data['close'].iloc[-1]/data['close'].iloc[0] - 1
        return index_return
    finally:
        pass



def get_index_log_rate_by_period(index_codes):
    try:
        query = """
        select index_code, end_date, LOG(growth_rate + 1) index_log_return
        from index_daily_quote
        where index_code in {}
        """ .format(str(tuple(index_codes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_index_last_close(star_date):
    try:
        query = """select index_code index_name, close last_close from index_daily_quote 
            where  end_date <='{}'and index_code in ('CN6070', 'CN6072')
            order by end_date desc  limit 2
                        """.format(star_date)
        data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data_p
    finally:
        pass


def get_index_close_data(star_date, end_date):
    try:
        query = """select index_code index_name, close,end_date from index_daily_quote 
            where  end_date >='{}'and  end_date <='{}'and index_code in ('CN6070', 'CN6072')
            order by end_date  
                        """.format(star_date, end_date)
        data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return data_p
    finally:
        pass


def get_index_max_close(end_date, index_code):
    try:
        query = """select index_code, close from index_daily_quote 
            where end_date <'{}'and index_code ='{}'  
            order by end_date desc limit 1
                        """.format(end_date, index_code)
        data_p = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))['close'].tolist()
        data_p = data_p[0]
        return data_p
    finally:
        pass

def get_index_close_times_return(index_codes,times):
    """
    提取特定指数的行情
    """
    try:
        query = """
            select index_code , close , end_date 
            from index_daily_quote  where index_code = '{}' and end_date in {}
            """.format(index_codes, str(tuple(times)).replace(',)', ')'))
        index_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        # index_data['rf'] = index_data['ClosePrice'] / index_data['PrevClosePrice'] - 1
        # index_data = index_data[['TradingDay', 'rf']]

        return index_data
    finally:
        pass


def get_index_benchmark_type(index_code):
    """
    提取特定指数的行情
    """
    try:
        query = """
            SELECT b.SecuCode,a.IndexCode InnerCode,a.RelaMainIndexCode,a.RelaMainCode 
            FROM jydb.LC_IndexBasicInfo a JOIN jydb.SecuMain b ON a.IndexCode =b.InnerCode 
            WHERE b.SecuCode = '{index_code}'
            """.format(index_code=index_code)
        index_data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        index_list = []
        if index_data.empty:
            return ''
        else:
            index_list.extend(index_data['InnerCode'].tolist())
            if index_data['RelaMainCode'].tolist()[0] != None:
                index_list.extend(index_data['RelaMainCode'].tolist())

        query_list = """
                    SELECT 
                    CASE WHEN TypeCodeLevel1 = 101 THEN 'H00985'
                         WHEN TypeCodeLevel1 = 102 AND RegionCode = 301 THEN '892400'
                         WHEN TypeCodeLevel1 = 103 AND RegionCode = 302 THEN '712129'
                         WHEN TypeCodeLevel1 = 103 AND RegionCode IN (305,306) THEN 'SPXT'
                         WHEN TypeCodeLevel1 = 103 AND RegionCode = 304 THEN '302000'
                         WHEN TypeCodeLevel1 = 103 AND RegionCode = 303 THEN '892400'
                         WHEN TypeCodeLevel1 = 104 AND RegionCode = 307 THEN 'HSIRH'
                         WHEN TypeCodeLevel1 = 104 AND RegionCode IN (308,309,310,311,312,313) THEN 'SPXT'
                         WHEN TypeCodeLevel1 = 105 THEN 'NHCI'
                         WHEN TypeCodeLevel1 = 106 THEN 'CBA00101'
                        ELSE ''
                    END benchmark_type
                    FROM jywinnet.`SHZQ_IndexType_TracedIndex` WHERE IfLatest =1
                    AND IndexMainInnerCode in {index_list} OR IndexInnerCode in {index_list}
                    """.format(index_list=str(tuple(index_list)).replace(',)', ')'))
        index_data = pd.read_sql(query_list, DbUtil.get_conn('zhijunfund'))
        if index_data.empty:
            return ''
        benchmark_type = index_data['benchmark_type'].tolist()[0]
        return benchmark_type
    except Exception as e:
        return ''

def get_index_baseDate(index_code):
    try:
        query = """SELECT b.SecuCode, a.IndexCode,PubDate,BaseDate,BasePoint FROM jydb.LC_IndexBasicInfo a JOIN jydb.SecuMain b ON a.IndexCode =b.InnerCode WHERE b.SecuCode = '{}' 
        """.format(index_code)
        data_p = pd.read_sql(query, DbUtil.get_conn('jydb'))['BaseDate'].tolist()
        data_p = data_p[0]
        return data_p
    except Exception as e:
        return None