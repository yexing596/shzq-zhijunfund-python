
import pandas as pd
from app.utils import *


def get_scenario_stats(personal_code, manager_type, end_date):
    try:
        query = f"""
                select 
                case when bull = '' then null else bull end as bull, 
                case when bear = '' then null else bear end as bear, 
                case when market_capture_up = '' then null else market_capture_up end as market_capture_up, 
                case when market_capture_down = '' then null else market_capture_down end as market_capture_down
                from fund_manager_scenario_stats_shzq
                where end_date = (
                select max(end_date) end_date
                from fund_manager_scenario_stats_shzq
                where PersonalCode = {personal_code}
                and manager_type = {manager_type}
                and end_date <= '{end_date}')
                and PersonalCode = {personal_code}
                and manager_type = {manager_type}
                """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass
