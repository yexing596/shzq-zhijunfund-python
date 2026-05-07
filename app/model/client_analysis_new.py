import pandas as pd
import numpy as np
from app.repository.fund_change_new import *
from app.model.fund_return_risk import calculate_maximum_drawdown
from app.model.client_holding_analysis import get_client_holding_period, calculate_transaction_cost, total_profit, \
    update_client_holding_by_code_and_quarter
from app.model.indicator_calculator import calculate_annualized_volatility
from app.repository.client_holding_summary_new import *
from app.repository.t_sys_client import get_all_clients
from app.repository.client_transaction_new import *
from app.repository.fund_information import get_fund_innercodes
from app.repository.MF_SharesSplit import *
from app.repository.client_holding_by_quarter_new import *
from app.utils import *
from app.common.log import logger


def calculate_client_indicators(cum_income, start_date, end_date):
    if len(cum_income) >= 1:
        client_daily_return = cum_income[['EndDate', 'sum_last_return']]
        client_daily_return = client_daily_return.rename(columns={
            'sum_last_return': 'client_return'})
        client_return = client_daily_return[(client_daily_return['EndDate'] >= start_date)
                                            & (client_daily_return['EndDate'] <= end_date)]
        if client_return.empty:
            return {}
        client_return = client_return.sort_values(by='EndDate')
        client_return = client_return.fillna(0)
        # client_return.loc[client_return['EndDate'] == client_return['EndDate'].min(), 'client_return'] = 0
        portfolio_daily_return = client_return.set_index('EndDate')
        portfolio_daily_return = np.log(portfolio_daily_return + 1)
        portfolio_daily_return = portfolio_daily_return.reset_index()
        interval_return = (np.exp(portfolio_daily_return['client_return'].cumsum()) - 1).iloc[-1]
        start = portfolio_daily_return['EndDate'].iloc[0]
        end = portfolio_daily_return['EndDate'].iloc[-1]

        maximum_drawdown = calculate_maximum_drawdown(pd.concat([pd.Series(0), portfolio_daily_return['client_return']]))

        day_num = (end - start).days + 1
        annual_return = (1 + interval_return) ** (1 / (day_num / 365)) - 1
        volatility = calculate_annualized_volatility(portfolio_daily_return['client_return'], freq='daily')
        sharpe = (annual_return - 0.03) / volatility
        indicators = {'interval_return': interval_return, 'maximum_drawdown': maximum_drawdown,
                      'annual_return': annual_return, 'volatility': volatility, 'sharpe': sharpe}
        # indicators.update(interval_dict)
        return indicators
    else:
        return {}


def update_all_clients_indicators(request_id, type):
    dividend_reinvests = [0, 1]
    all_clients = get_all_clients()
    if all_clients.empty:
        return {'no clients'}
    users = all_clients['create_user'].unique().tolist()
    logger.info(users)
    for user_id in users:
        logger.info('start to update user: %s' % (user_id))
        clients = all_clients[all_clients['create_user'] == user_id]['client_id'].tolist()
        for client_id in clients:
            for dividend_reinvest in dividend_reinvests:
                logger.info('start to update client: %s' % (client_id))
                period = get_client_holding_period(request_id, type, user_id, client_id, dividend_reinvest)
                transaction_all = get_client_transaction_all(user_id, client_id, dividend_reinvest)
                transaction_all = transaction_all[transaction_all['transaction'] != -1]
                transaction_all = transaction_all.reset_index(level=0, drop=True)
                if period.empty:
                    continue
                first_transact_date = transaction_all['tradingDay'].min()
                transaction_all = calculate_transaction_cost(transaction_all)
                total_cost = transaction_all['total_cost'].sum()
                start_date = period[period['period_name'] == 'since_founded']['start_date'].iloc[0]
                end_date = period[period['period_name'] == 'since_founded']['end_date'].iloc[0]
                cum_income, total_dividend = total_profit(user_id, client_id, dividend_reinvest)

                client_nv = cum_income[['EndDate', 'sum_last_return', 'sum_last_profit']]
                client_nv = client_nv.rename(columns={'EndDate': 'end_date', 'sum_last_return': 'daily_return',
                                                      'sum_last_profit': 'daily_profit'})
                client_nv['client_id'] = client_id
                client_nv['user_id'] = user_id
                client_nv['dividend_reinvest'] = dividend_reinvest
                if len(cum_income) > 0:
                    client_nv = client_nv.iloc[1:]
                    total_income = cum_income['sum_cum_profit'].iloc[-1]
                DbHandleUtil.save('client_nv', client_nv, 'zhijunfund', ext_sql="""delete from client_nv where user_id = %s
                and client_id = %s and dividend_reinvest = %s""" % (user_id, client_id, dividend_reinvest))

                indicators = calculate_client_indicators(cum_income, start_date, end_date)
                if len(indicators) == 0:
                    continue
                df = pd.DataFrame({'user_id': [user_id], 'client_id': [client_id], 'start_date': [first_transact_date],
                                   'interval_return': [indicators['interval_return']],
                                   'maximum_drawdown': [indicators['maximum_drawdown']],
                                   'annual_return': [indicators['annual_return']],
                                   'volatility': [indicators['volatility']],
                                   'sharpe': [indicators['sharpe']],
                                   'total_dividend': [total_dividend],
                                   'total_cost': [total_cost],
                                   'total_income': [total_income],
                                   'dividend_reinvest': [dividend_reinvest]})
                if not df.empty:
                    DbHandleUtil.save('client_indicators', df, 'zhijunfund')

                result = update_client_allocation(request_id, type, user_id, client_id, dividend_reinvest)
    return {'if_success': 'success'}


def update_client_indicators(request_id, type, user_id, client_id):
    dividend_reinvests = [0, 1]
    for dividend_reinvest in dividend_reinvests:
        period = get_client_holding_period(request_id, type, user_id, client_id, dividend_reinvest)
        transaction_all = get_client_transaction_all(user_id, client_id, dividend_reinvest)
        transaction_all = transaction_all[transaction_all['transaction'] != -1]
        transaction_all = transaction_all.reset_index(level=0, drop=True)
        if period.empty:
            return {'no update'}
        first_transact_date = transaction_all['tradingDay'].min()
        transaction_all = calculate_transaction_cost(transaction_all)
        total_cost = transaction_all['total_cost'].sum()
        start_date = period[period['period_name'] == 'since_founded']['start_date'].iloc[0]
        end_date = period[period['period_name'] == 'since_founded']['end_date'].iloc[0]
        cum_income, total_dividend = total_profit(user_id, client_id, dividend_reinvest)
        client_nv = cum_income[['EndDate', 'sum_last_return', 'sum_last_profit']]
        client_nv = client_nv.rename(columns={'EndDate': 'end_date', 'sum_last_return': 'daily_return',
                                              'sum_last_profit': 'daily_profit'})
        client_nv['client_id'] = client_id
        client_nv['user_id'] = user_id
        client_nv['dividend_reinvest'] = dividend_reinvest
        if len(cum_income) > 0:
            client_nv = client_nv.iloc[1:]
            total_income = cum_income['sum_cum_profit'].iloc[-1]
        DbHandleUtil.save('client_nv', client_nv, 'zhijunfund', ext_sql="""delete from client_nv where user_id = %s
                    and client_id = %s and dividend_reinvest = %s""" % (user_id, client_id, dividend_reinvest))
        indicators = calculate_client_indicators(cum_income, start_date, end_date)
        if len(indicators) == 0:
            return {'no update'}
        df = pd.DataFrame({'user_id': [user_id], 'client_id': [client_id], 'start_date': [first_transact_date],
                           'interval_return': [indicators['interval_return']],
                           'maximum_drawdown': [indicators['maximum_drawdown']],
                           'annual_return': [indicators['annual_return']],
                           'volatility': [indicators['volatility']],
                           'sharpe': [indicators['sharpe']],
                           'total_dividend': [total_dividend],
                           'total_cost': [total_cost],
                           'total_income': [total_income],
                           'dividend_reinvest': [dividend_reinvest]})
        if not df.empty:
            DbHandleUtil.save('client_indicators', df, 'zhijunfund')

        result = update_client_allocation(request_id, type, user_id, client_id, dividend_reinvest)
    return {'if_success': 'success'}


def update_all_clients_holding_by_quarter(request_id, type):
    """
    按照用户、客户循环更新当前持仓的收益。不通过上一日的持仓数据增量更新收益的原因是基金的
    分红、拆分等信息的录入有可能会有较长时间的滞后。此方法虽然效率不是最高，但是计算结果
    最准确。

    Parameters
    ----------
    request_id
    type

    Returns
    -------

    """
    dividend_reinvests = [0, 1]
    clients = get_all_clients()  # 获取所有status = 'active'的用户、客户、基金
    if clients.empty:
        return {'no update'}
    length = len(clients)
    for i in np.arange(length):
        user_id = clients['create_user'].iloc[i]
        client_id = clients['client_id'].iloc[i]
        logger.info('user_id: %s' % user_id)
        logger.info('client_id: %s' % client_id)
        for dividend_reinvest in dividend_reinvests:
            transactions = get_client_transaction_all(user_id, client_id, dividend_reinvest)
            logger.info(transactions)
            if not transactions.empty:
                secucodes = transactions['secuCode'].unique().tolist()
                for fund_secucode in secucodes:
                    logger.info(fund_secucode)
                    if_success = update_client_holding_by_code_and_quarter(user_id, client_id, fund_secucode,
                                                                           dividend_reinvest)

        # 直接调用申购赎回时用于更新基金持仓收益的接口"update_client_holding_revenue"
    return {'success'}





# def client_holding_quarter_ends(request_id, type, user_id, client_id):
#     first_date = get_first_transaction_date(user_id, client_id)
#     if first_date.empty:
#         return pd.DataFrame()
#     first_date = first_date['tradingDay'].iloc[0]
#     today = pd.to_datetime(dt.datetime.today().strftime('%Y-%m-%d'))
#     date_list = list(
#     pd.date_range(pd.to_datetime(first_date), pd.to_datetime(today) + pd.offsets.QuarterBegin(1), freq='Q'))
#     date_list = date_list + [today]
#     date_list = np.unique(date_list).tolist()
#     date_list.sort(reverse=True)
#     return date_list


def get_client_holding_funds(user_id, client_id, start_date, dividend_reinvest):
    try:
        query = """
        select client_id, secucode, end_date, amount, unitnv
        from client_holding_by_quarter
        where user_id = %s 
        and client_id = %s 
        and dividend_reinvest = %s 
        and end_date >= '%s'
        """ % (user_id, client_id, dividend_reinvest, start_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def calculate_client_fund_allocation(user_id, client_id, start_date, dividend_reinvest):
    client_holding = get_client_holding_funds(user_id, client_id, start_date, dividend_reinvest)
    client_holding['holding_value'] = client_holding['amount'] * client_holding['unitnv']
    holding_value_by_date = client_holding.groupby('end_date')['holding_value'].sum().reset_index()
    holding_value_by_date = holding_value_by_date.rename(columns={'holding_value': 'total_value'})
    client_holding = client_holding.merge(holding_value_by_date, on='end_date', how='left')
    client_holding = client_holding.sort_values(by='end_date')
    client_holding['ratio'] = client_holding['holding_value']/client_holding['total_value']
    return client_holding


def get_funds_assetallocation(secucodes, start_date, dates):
    try:
        query = """
        select secucode, report_date, asset_type, ratio_asset, ratio_nv
        from fund_assetallocation
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        
        UNION 
        
        select secucode, report_date, 'QDII' as asset_type, ratio_asset, ratio_nv
        from qdii_assetallocation
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        if data.empty:
            query = """
            select secucode, report_date, asset_type, ratio_asset, ratio_nv
            from fund_assetallocation
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_assetallocation
            where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            
            UNION 
            
            select secucode, report_date, 'QDII' as asset_type, ratio_asset, ratio_nv
            from qdii_assetallocation
            where secucode in {secucodes}
            and report_date = (select max(report_date) from qdii_assetallocation
            where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_industryallocation(secucodes, start_date, dates):
    try:
        query = """
        select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
        from fund_industryallocation fi 
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
            from fund_industryallocation fi 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_industryallocation where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and port_type = 0
            and secucode in {secucodes})
            and port_type = 0
            
            union 
            
            select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
            from fund_industryallocation fi 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_industryallocation where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
            and port_type = 1
            and secucode in {secucodes})
            and port_type = 1
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            data_1 = data[data['port_type'] == 1]
            if data_1.empty:
                query = """
                        select fi.report_date, fi.secucode, fi.standard, fi.industry, fi.ratio_nv, fi.port_type
                        from fund_industryallocation fi 
                        where secucode in {secucodes}
                        and report_date <= '{start_date}'
                        and fi.port_type = 1
                        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
                        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'),
                                   start_date=start_date)

                data_1s = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
                data_1s = data_1s[data_1s['report_date'] == data_1s['report_date'].max()]
                data = data.append(data_1s)
        return data
    finally:
        pass


def get_funds_sectorallocation(secucodes, start_date, dates):
    try:
        query = """
        select report_date, secucode, sector, ratio_nv, port_type
        from fund_sectorallocation fi 
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select report_date, secucode, sector, ratio_nv, port_type
            from fund_sectorallocation fi 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_sectorallocation where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31')
            and secucode in {secucodes}
            and port_type = 0)
            and port_type = 0
            
            union 
            
            select report_date, secucode, sector, ratio_nv, port_type
            from fund_sectorallocation fi 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_sectorallocation where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('6-30', '12-31')
            and secucode in {secucodes}
            and port_type = 1)
            and port_type = 1
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_keystock(secucodes, start_date, dates):
    try:
        query = """
        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from fund_keystock 
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        
        UNION 
        
        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from qdii_keystock 
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
            from fund_keystock 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_keystock where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            
            UNION 

            select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
            from qdii_keystock 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from qdii_keystock where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_stockdetail(secucodes, start_date, dates):
    try:
        query = """
        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from fund_stockdetail
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('6-30', '12-31') 

        UNION 

        select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
        from qdii_stockdetail
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
            from fund_stockdetail
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_stockdetail where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
            and secucode in {secucodes})
            
            UNION 

            select report_date, secucode, stock_innercode, stock_code, stock_abbr, ratio_nv, industry
            from qdii_stockdetail
            where secucode in {secucodes}
            and report_date = (select max(report_date) from qdii_stockdetail where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('6-30', '12-31') 
            and secucode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_bondtype(secucodes, start_date, dates):
    try:
        query = """
        select report_date, secucode, bond_type, ratio_nv
        from fund_bondtype 
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select report_date, secucode, bond_type, ratio_nv
            from fund_bondtype 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_bondtype where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_bondrating(secucodes, start_date, dates):
    try:
        query = """
        select report_date, secucode, rating_type, bond_rating, ratio_nv
        from fund_bondrating
        where secucode in {secucodes}
        and report_date in {date}
        and rating_type in (1, 2)
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select report_date, secucode, rating_type, bond_rating, ratio_nv
            from fund_bondrating
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_bondrating where report_date < '{start_date}'
            and rating_type in (1, 2)
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            and rating_type in (1, 2)
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_keybond(secucodes, start_date, dates):
    try:
        query = """
        select report_date, secucode, bond_code, bond_abbr, ratio_nv
        from fund_keybond
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 

        UNION 

        select report_date, secucode, bond_code, bond_abbr, ratio_nv
        from qdii_keybond 
        where secucode in {secucodes}
        and report_date in {date}
        and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select report_date, secucode, bond_code, bond_abbr, ratio_nv
            from fund_keybond
            where secucode in {secucodes}
            and report_date = (select max(report_date) from fund_keybond where report_date < '{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            
            UNION 

            select report_date, secucode, bond_code, bond_abbr, ratio_nv
            from qdii_keybond 
            where secucode in {secucodes}
            and report_date = (select max(report_date) from qdii_keybond where report_date <'{start_date}'
            and date_format(report_date, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and secucode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_stockstyle(secucodes, start_date, dates):
    try:
        query = """
        select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
        from fund_style_squared_up_all_stock
        where SecuCode in {secucodes}
        and EndDate in {date}
        and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
            from fund_style_squared_up_all_stock
            where SecuCode in {secucodes}
            and EndDate = (select max(EndDate) from fund_style_squared_up_all_stock where EndDate < '{start_date}'
            and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and SecuCode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_funds_bondstyle(secucodes, start_date, dates):
    try:
        query = """
        select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
        from fund_style_squared_up_bond
        where SecuCode in {secucodes}
        and EndDate in {date}
        and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
        """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), date=str(tuple(dates)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            query = """
            select EndDate report_date, SecuCode secucode, Style style, Ratio ratio_nv
            from fund_style_squared_up_bond
            where SecuCode in {secucodes}
            and EndDate = (select max(EndDate) from fund_style_squared_up_bond where EndDate < '{start_date}'
            and date_format(EndDate, '%c-%e') in ('3-31','6-30','9-30','12-31') 
            and SecuCode in {secucodes})
            """.format(secucodes=str(tuple(secucodes)).replace(',)', ')'), start_date=start_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def sync_client_assetallocation(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_assetallocation(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_asset'] = df['ratio_asset'] * df['ratio']
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['report_date', 'asset_type']).apply(lambda x: x[['ratio_asset', 'ratio_nv']].sum())
    client_allocation = client_allocation.reset_index()
    client_allocation['user_id'] = user_id
    client_allocation['client_id'] = client_id
    client_allocation['dividend_reinvest'] = dividend_reinvest
    DbHandleUtil.save('client_assetallocation', client_allocation, 'zhijunfund', ext_sql="""
    delete from client_assetallocation where user_id = %s and client_id = %s and dividend_reinvest = %s
    """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client asset allocation success'}


def sync_client_industryallocation(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_industryallocation(secucodes, start_date, dates)
    for port_type in [0, 1]:
        df_temp = df[df['port_type'] == port_type]
        df_max_date = df_temp['report_date'].max()
        if max_date != df_max_date:
            df_max = df_temp[df_temp['report_date'] == df_max_date]
            df_max['report_date'] = max_date
            df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.reset_index(level=0, drop=True)
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df.loc[df['standard'].isin([6, 16, 17]), 'industry'] = 'QDII'
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['standard', 'port_type', 'report_date', 'industry']).apply(lambda x: x[['ratio_nv']].sum())
    client_allocation = client_allocation.reset_index()
    client_allocation['user_id'] = user_id
    client_allocation['client_id'] = client_id
    client_allocation['dividend_reinvest'] = dividend_reinvest
    DbHandleUtil.save('client_industryallocation', client_allocation, 'zhijunfund', ext_sql="""
    delete from client_industryallocation where user_id = %s and client_id = %s and dividend_reinvest = %s
    """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client industry allocation success'}

def sync_client_sectorallocation(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_sectorallocation(secucodes, start_date, dates)
    for port_type in [0, 1]:
        df_temp = df[df['port_type'] == port_type]
        df_max_date = df_temp['report_date'].max()
        if max_date != df_max_date:
            df_max = df_temp[df_temp['report_date'] == df_max_date]
            df_max['report_date'] = max_date
            df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['port_type', 'report_date', 'sector'])['ratio_nv'].sum()
    client_allocation = client_allocation.reset_index()
    client_allocation['user_id'] = user_id
    client_allocation['client_id'] = client_id
    client_allocation['dividend_reinvest'] = dividend_reinvest
    DbHandleUtil.save('client_sectorallocation', client_allocation, 'zhijunfund', ext_sql="""
    delete from client_sectorallocation where user_id = %s and client_id = %s and dividend_reinvest = %s
    """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client sector allocation success'}


def fill_changes(df, share_name, share_change, asset_name, port_type):
    df = df.sort_values(by=[asset_name, 'report_date'], ascending=[True, False])
    # df['date_diff'] = df.groupby([asset_name])['report_date'].diff(periods=-1)
    df[share_name] = df[share_name].replace({None: np.nan})
    df[share_change] = df.groupby([asset_name])[share_name].diff(periods=-1)
    # if port_type == 0:
    #     df.loc[df['date_diff'] > '93 days', share_change] = np.nan
    # else:
    #     df.loc[df['date_diff'] > '190 days', share_change] = np.nan
    df.loc[df[share_change] > 0, 'changes'] = '增持'
    df.loc[df[share_change] < 0, 'changes'] = '减持'
    df.loc[df[share_change] == 0, 'changes'] = '不变'
    df.loc[df[share_change].isnull(), 'changes'] = '新进'
    # df.drop(columns='date_diff', inplace=True)
    return df


def sync_client_keystock(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_keystock(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_allocation = df.groupby(['report_date', 'stock_code'])['ratio_nv'].sum()
    client_allocation = client_allocation.reset_index()
    client_allocation = client_allocation.sort_values(by=['report_date', 'ratio_nv'],
                                                      ascending=[True, False])
    client_keystock = client_allocation.groupby('report_date').apply(
        lambda x: x.iloc[0:10]).reset_index(level=0, drop=True)
    stock_info = df[['report_date', 'stock_innercode', 'stock_code', 'stock_abbr', 'industry']].drop_duplicates()
    client_keystock = client_keystock.merge(stock_info,
                                            on=['report_date', 'stock_code'], how='left')
    client_keystock = fill_changes(client_keystock, share_name='ratio_nv', share_change='ratio_change',
                                   asset_name='stock_code', port_type=0)
    client_keystock['user_id'] = user_id
    client_keystock['client_id'] = client_id
    client_keystock['dividend_reinvest'] = dividend_reinvest
    client_keystock = client_keystock.drop('ratio_change', axis=1)
    client_keystock = client_keystock.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    DbHandleUtil.save('client_keystock', client_keystock, 'zhijunfund', ext_sql="""
        delete from client_keystock where user_id = %s and client_id = %s and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client keystock success'}


def sync_client_stockdetail(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_stockdetail(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_stockdetail = df.groupby(['report_date', 'stock_code'])['ratio_nv'].sum()
    client_stockdetail = client_stockdetail.reset_index()
    client_stockdetail = client_stockdetail.sort_values(by=['report_date', 'ratio_nv'],
                                                        ascending=[True, False])
    stock_info = df[['report_date', 'stock_innercode', 'stock_code', 'stock_abbr', 'industry']].drop_duplicates()
    client_stockdetail = client_stockdetail.merge(stock_info,
                                                  on=['report_date', 'stock_code'], how='left')
    client_stockdetail = fill_changes(client_stockdetail, share_name='ratio_nv', share_change='ratio_change',
                                      asset_name='stock_code', port_type=0)
    client_stockdetail['user_id'] = user_id
    client_stockdetail['client_id'] = client_id
    client_stockdetail['dividend_reinvest'] = dividend_reinvest
    client_stockdetail = client_stockdetail.drop('ratio_change', axis=1)
    client_stockdetail = client_stockdetail[client_stockdetail['ratio_nv']>=0.0001]
    client_stockdetail = client_stockdetail.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    client_stockdetail = client_stockdetail.reset_index(level=0, drop=True)
    DbHandleUtil.save('client_stockdetail', client_stockdetail, 'zhijunfund', ext_sql="""
            delete from client_stockdetail where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client stockdetail success'}


def sync_client_bondtype(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_bondtype(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_bondtype = df.groupby(['report_date', 'bond_type'])['ratio_nv'].sum()
    client_bondtype = client_bondtype.reset_index()
    client_bondtype = client_bondtype.sort_values(by=['bond_type', 'report_date'], ascending=[True, False])
    # client_bondtype['ratio_nv'] = client_bondtype['ratio_nv'].replace({None: np.nan})
    client_bondtype['ratio_change'] = client_bondtype.groupby('bond_type')['ratio_nv'].diff(periods=-1)
    client_bondtype.loc[client_bondtype['ratio_change'].isnull(), 'ratio_change'] = client_bondtype['ratio_nv']
    client_bondtype['user_id'] = user_id
    client_bondtype['client_id'] = client_id
    client_bondtype['dividend_reinvest'] = dividend_reinvest
    client_bondtype = client_bondtype.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    DbHandleUtil.save('client_bondtype', client_bondtype, 'zhijunfund', ext_sql="""
        delete from client_bondtype where user_id = %s and client_id = %s and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client bond type success'}


def sync_client_bondrating(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_bondrating(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_bondrating = df.groupby(['report_date', 'rating_type', 'bond_rating'])['ratio_nv'].sum()
    client_bondrating = client_bondrating.reset_index()
    client_bondrating = client_bondrating.sort_values(by=['rating_type', 'bond_rating', 'report_date'],
                                                      ascending=[True, True, False])
    client_bondrating['ratio_nv'] = client_bondrating['ratio_nv'].replace({None: np.nan})
    client_bondrating['ratio_change'] = client_bondrating.groupby(['rating_type', 'bond_rating'])['ratio_nv'].diff(periods=-1)
    client_bondrating.loc[client_bondrating['ratio_change'].isnull(), 'ratio_change'] = client_bondrating['ratio_nv']
    client_bondrating['user_id'] = user_id
    client_bondrating['client_id'] = client_id
    client_bondrating['dividend_reinvest'] = dividend_reinvest
    client_bondrating = client_bondrating.sort_values(by=['report_date', 'rating_type', 'ratio_nv'], ascending=[True, True, False])
    DbHandleUtil.save('client_bondrating', client_bondrating, 'zhijunfund', ext_sql="""
            delete from client_bondrating where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client bond rating success'}


def sync_client_keybond(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_keybond(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio_nv'] = df['ratio_nv'] * df['ratio']
    client_keybond = df.groupby(['report_date', 'bond_code'])['ratio_nv'].sum()
    client_keybond = client_keybond.reset_index()
    client_keybond = client_keybond.sort_values(by=['report_date', 'ratio_nv'],
                                                ascending=[True, False])
    client_keybond = client_keybond.groupby('report_date').apply(
        lambda x: x.iloc[0:5]).reset_index(level=0, drop=True)
    bond_info = df[['report_date', 'bond_code', 'bond_abbr']].drop_duplicates()
    client_keybond = client_keybond.merge(bond_info,
                                          on=['report_date', 'bond_code'], how='left')
    client_keybond = fill_changes(client_keybond, share_name='ratio_nv', share_change='ratio_change',
                                  asset_name='bond_code', port_type=0)
    client_keybond['user_id'] = user_id
    client_keybond['client_id'] = client_id
    client_keybond['dividend_reinvest'] = dividend_reinvest
    client_keybond = client_keybond.drop('ratio_change', axis=1)
    client_keybond = client_keybond.sort_values(by=['report_date', 'ratio_nv'], ascending=[True, False])
    DbHandleUtil.save('client_keybond', client_keybond, 'zhijunfund', ext_sql="""
        delete from client_keybond where user_id = %s and client_id = %s and dividend_reinvest = %s
        """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client keybond success'}


def sync_client_stockstyle(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_stockstyle(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio'] = df['ratio_nv'] * df['ratio']
    client_stockstyle = df.groupby(['report_date', 'style'])['ratio'].sum()
    client_stockstyle = client_stockstyle.reset_index()
    client_stockstyle['user_id'] = user_id
    client_stockstyle['client_id'] = client_id
    client_stockstyle['port_type'] = 1
    client_stockstyle['dividend_reinvest'] = dividend_reinvest
    DbHandleUtil.save('client_stock_style', client_stockstyle, 'zhijunfund', ext_sql="""
            delete from client_stock_style where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client stock style success'}


def sync_client_bondstyle(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest):
    secucodes = fund_allocation['secucode'].unique().tolist()
    max_date = fund_allocation['report_date'].max()
    df = get_funds_bondstyle(secucodes, start_date, dates)
    df_max_date = df['report_date'].max()
    if max_date != df_max_date:
        df_max = df[df['report_date'] == df_max_date]
        df_max['report_date'] = max_date
        df = df.append(df_max)
    df = df[df['report_date'] >= start_date]
    if df.empty:
        return {'no update'}
    df = df.merge(fund_allocation[['secucode', 'report_date', 'ratio']], on=['secucode', 'report_date'], how='left')
    df['ratio'] = df['ratio'].fillna(0)
    df['ratio'] = df['ratio_nv'] * df['ratio']
    client_bondstyle = df.groupby(['report_date', 'style'])['ratio'].sum()
    client_bondstyle = client_bondstyle.reset_index()
    df_temp = client_bondstyle.groupby('report_date')['ratio'].sum().reset_index().rename(columns={'ratio': 'ratio_all'})
    client_bondstyle = client_bondstyle.merge(df_temp, on='report_date', how='left')
    client_bondstyle['ratio'] = client_bondstyle['ratio']/client_bondstyle['ratio_all']
    client_bondstyle['user_id'] = user_id
    client_bondstyle['client_id'] = client_id
    client_bondstyle['dividend_reinvest'] = dividend_reinvest
    client_bondstyle = client_bondstyle.drop('ratio_all', axis=1)
    DbHandleUtil.save('client_bond_style', client_bondstyle, 'zhijunfund', ext_sql="""
            delete from client_bond_style where user_id = %s and client_id = %s and dividend_reinvest = %s
            """ % (user_id, client_id, dividend_reinvest))
    return {'if success': 'update client bond style success'}


def update_client_allocation(request_id, type, user_id, client_id, dividend_reinvest):
    date = get_client_holding_quarters(user_id, client_id, dividend_reinvest)
    if date.empty:
        return {'no update'}
    start_date = date['end_date'].iloc[0]
    dates = pd.to_datetime(date['end_date'].unique().tolist())
    fund_allocation = calculate_client_fund_allocation(user_id, client_id, start_date, dividend_reinvest)
    fund_allocation = fund_allocation.rename(columns={'end_date': 'report_date'})
    result = sync_client_assetallocation(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_industryallocation(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_sectorallocation(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_keystock(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_stockdetail(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_bondtype(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_bondrating(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_keybond(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_stockstyle(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    result = sync_client_bondstyle(fund_allocation, start_date, dates, user_id, client_id, dividend_reinvest)
    logger.info(result)
    return {'if success': 'update client allocation success'}






if __name__ == '__main__':
    request_id = '111'
    type = '222'
    user_id = 1
    client_id = 313
    start_date = '2023-3-3'

    date = update_client_indicators(request_id, type, user_id, client_id)
    # print(date)
    # logger.info(date)
    # start_date = date['end_date'].iloc[0]
    # logger.info(start_date)
    # dates = pd.to_datetime(date['end_date'].unique().tolist())
    # fund_allocation = calculate_client_fund_allocation(user_id, client_id, start_date)
    # logger.info(fund_allocation)
    # fund_allocation = fund_allocation.rename(columns={'end_date': 'report_date'})
    #
    # result = sync_client_industryallocation(fund_allocation, start_date, dates, user_id, client_id)
    # logger.info(result)