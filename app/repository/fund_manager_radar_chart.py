
import pandas as pd
from app.utils import *


def get_delta_percentile(personal_code):
    try:
        query = f"""
                select delta_percentile, period
                from fund_manager_radar_chart
                where PersonalCode = {personal_code}
                and period in (1, 3)
                and TradingDay = 
                    (
                    select max(TradingDay)
                    from fund_manager_radar_chart
                    )
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        if data.empty:
            return data
        if not data[data['period'] == 3].empty:
            return data[data['period'] == 3].drop(columns=['period'])
        else:
            return data[data['period'] == 1].drop(columns=['period'])
    finally:
        pass


def get_ret_risk_percentile(personal_code):
    try:
        query = f"""
                select period, ex_annual_return_percentile,
                       maximum_drawdown_percentile,
                       sharpe_percentile, down_std_percentile
                from fund_manager_radar_chart
                where PersonalCode = {personal_code}
                and period in (1, 3, 5)
                and TradingDay = 
                    (
                    select max(TradingDay)
                    from fund_manager_radar_chart
                    )
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_ret_risk_percentile_by_date(personal_code, end_date):
    try:
        query = """
                select period, ex_annual_return_percentile,
                       maximum_drawdown_percentile,
                       sharpe_percentile, down_std_percentile
                from fund_manager_radar_chart
                where PersonalCode = {personal_code}
                and period in (1, 3, 5)
                and TradingDay = 
                    (
                    select max(TradingDay)
                    from fund_manager_radar_chart
                    where PersonalCode = {personal_code}
                    and TradingDay <= '{date}'
                    )
                """.format(personal_code=personal_code, date=end_date)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
