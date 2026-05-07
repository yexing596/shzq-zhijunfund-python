import pandas as pd
import datetime
from app.common.log import logger
from app.utils import *

def get_index_data_2(type_name, start_date, end_date):
    # 从mutual_rund_index_2表中取数据

    query = """
            SELECT TradingDay, type_name_2, index_level
            FROM zhijunfund.mutual_fund_index_2
            WHERE type_name_2 = '%s' AND TradingDay >= '%s' AND TradingDay <= '%s'
        """ % (type_name, start_date, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return  data


def get_index_data_with_rating_2(type_name, start_date, end_date, rating):
    # 从mutual_rund_index_with_rating_2表中取数据

    query = """
            SELECT TradingDay, type_name_2, index_level
            FROM zhijunfund.mutual_fund_index_with_rating_2
            WHERE type_name_2 = '%s' AND rating = '%s' AND TradingDay >= '%s' AND TradingDay <= '%s'
        """ % (type_name, rating, start_date, end_date)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return  data


def get_last_fund_index_2(type_name):
    # 取上一个TradingDay的index_level

    query = """SELECT TradingDay, index_level
            FROM zhijunfund.mutual_fund_index_2
            WHERE TradingDay = (SELECT MAX(TradingDay)
            FROM zhijunfund.mutual_fund_index_2
            WHERE type_name_2 = '%s') AND type_name_2 = '%s'    
        """ % (type_name, type_name)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data['TradingDay'].loc[0], data['index_level'].loc[0]


def get_last_fund_index_with_rating_2(type_name, rating):
    # 取上一个TradingDay的index_level

    query = """SELECT TradingDay, index_level
            FROM zhijunfund.mutual_fund_index_with_rating_2
            WHERE TradingDay = (SELECT MAX(TradingDay)
            FROM zhijunfund.mutual_fund_index_with_rating_2
            WHERE type_name_2 = '%s' AND rating = '%s') AND type_name_2 = '%s' AND rating = '%s'
        """ % (type_name, rating, type_name, rating)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data['TradingDay'].loc[0], data['index_level'].loc[0]


def move_indices_2(type_name):
    # 从mutual_fund_index_1表中取出2014-8-1之后的所有数据，
    # 按照2014-8-1这一天的指数值归一化，作为0星级存进mutual_fund_index_with_rating_1

    query1 = """
            SELECT index_level
            FROM zhijunfund.mutual_fund_index_2
            WHERE type_name_2 = '%s' AND TradingDay = '2014-08-01'
        """ % (type_name)
    start_index = pd.read_sql(query1, DbUtil.get_conn('zhijunfund'))
    multiplier = start_index.values[0][0] / 100.0
    query2 = """
            SELECT TradingDay, SecuCode, type_name_2, index_ret, index_level/%s as index_level, num_universe, num_null
            FROM zhijunfund.mutual_fund_index_2
            WHERE type_name_2 = '%s' AND TradingDay >= '2014-08-01'
            ORDER BY TradingDay ASC
        """ % (multiplier, type_name)
    data = pd.read_sql(query2, DbUtil.get_conn('zhijunfund'))
    df = pd.DataFrame(
        {"TradingDay": data["TradingDay"], "SecuCode": data["SecuCode"], "type_name_2": data["type_name_2"],
         "rating": 0, "index_ret": data["index_ret"], "index_level": data["index_level"],
         "num_universe": data["num_universe"], "num_null": data["num_null"]})
    logger.info(df["index_level"].head())
    DbHandleUtil.save('mutual_fund_index_with_rating_2', df, 'zhijunfund')
    logger.info(type_name + " finished")
    return




