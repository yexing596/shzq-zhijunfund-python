import pandas as pd
from app.utils import *


def get_fund_scenarios():
    """
    获取影响较大的宏观金融事件

    Returns
    -------
    DataFrame

    """

    query = """
    SELECT scenario_type, scenario_name, start_date, end_date, description, scenario_status
    FROM zs_fund_scenarios
    """

    fund_scenarios = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if fund_scenarios.empty:
        return None

    return fund_scenarios
