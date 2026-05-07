import pandas as pd
from app.model.basic_func import *
from app.repository.fund_information import get_all_hist_funds
from app.repository.MF_ManagerExperience import *
from app.utils import *
import numpy as np
from app.common.log import logger

def sync_manager_experience(request_id, type):

    manager_experience = get_info_manager()
    DbHandleUtil.save('manager_experience', manager_experience, 'zhijunfund',
                      ext_sql="""delete from manager_experience""", del_data=False)
    return {'if_success': 'sucess'}


if __name__ == '__main__':
    request_id = 111
    type = 222
    df = sync_manager_experience(request_id, type)
