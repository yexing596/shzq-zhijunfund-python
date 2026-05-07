import pandas as pd
import numpy as np
import datetime
from app.repository.index_daily_quote import get_index_last_price

from app.utils import *
from app.common.log import logger

def get_shzq_scenarios_by_type(scene_code):
    query = """
    select msi.SceneName, ms.SceneCode, ms.StartDate, ms.EndDate 
    from SHZQ_MarketScene ms 
    join SHZQ_MarketSceneInfo msi 
    on ms.SceneCode = msi.SceneCode 
    and msi.SceneTypeCode = {scene_code}
    order by ms.StartDate
    """.format(scene_code=scene_code)
    scenarios = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
    return scenarios




def get_fund_max_update_time():
    query = """
                select scene_type_code,min(start_date) as end_date
                from fund_scenarios_return
where end_date =(select max(end_date)
                from fund_scenarios_return where scene_type_code in (101,102,103))
                group by scene_type_code
union
select scene_type_code,min(start_date) as end_date
                from fund_scenarios_return
where end_date =(select max(end_date)
                from fund_scenarios_return where scene_type_code =201)
                group by scene_type_code
                   """
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    if max_time.empty:
        max_updatetime = [[101, '2000-01-01'], [102, '2000-01-01'],
                          [103, '2010-01-05'], [201, '2000-01-01']]
    else:
        max_updatetime = max_time[['scene_type_code', 'end_date']].values.tolist()
    return max_updatetime

def get_scenarios_by_type(scene_code,end_date):
    max_index_time = get_index_last_price(['000300'])['end_date'].tolist()[0]
    query = """
    select msi.SceneName scene_name, ms.StartDate start_date, ms.EndDate  end_date
    from SHZQ_MarketScene ms 
    join SHZQ_MarketSceneInfo msi 
    on ms.SceneCode = msi.SceneCode 
    and msi.SceneTypeCode = {}
    and (ms.StartDate >= '{}')
    """.format(scene_code, end_date)

    scenarios = pd.read_sql(query, DbUtil.get_conn('jywinnet')).replace({None:pd.to_datetime(max_index_time)})
    return scenarios
