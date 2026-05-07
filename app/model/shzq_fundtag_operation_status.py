#! usr/bin/env python3
# -*- coding:utf-8 -*-

from datetime import date, timedelta
import traceback
import numpy as np
import pandas as pd
from app.common.log import logger
from app.utils import *


pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)
pd.set_option('display.width', None)
pd.set_option('display.max_colwidth', 1000)


def shzq_fundtag_operation_status():
    logger.info(f'shzq_fundtag_operation_status ------------------------------------------------')
    engine = DbUtil.get_engine('jydb')
    sql = """
    (select InnerCode,EstablishmentDate StartDate,ExpireDate EndDate,
    case when EstablishmentDate <= CURDATE() and (ExpireDate is null or ExpireDate > CURDATE()) 
    then 1 else 0 end as IfEffected,
    102410 as FundTag  from MF_FundArchives 
    where EstablishmentDate is not null and (ExpireDate >= CURDATE() or ExpireDate is null) order by EstablishmentDate)
    union
    (select InnerCode,InitialInfoPublDate StartDate,IssueStartDate EndDate,
    case when InitialInfoPublDate <= CURDATE() and (IssueStartDate is null or IssueStartDate > CURDATE()) 
    then 1 else 0 end as IfEffected,
    102411 as FundTag from MF_IssueAndListing 
    where IssueState = 1 order by InitialInfoPublDate)
    union 
    (select InnerCode,IssueStartDate StartDate,DATE_ADD(IssueEndDate,interval 1 day) EndDate,
    case when IssueStartDate <= CURDATE() and (IssueEndDate is null or DATE_ADD(IssueEndDate,interval 1 day) > CURDATE()) 
    then 1 else 0 end as IfEffected,102412 as FundTag from MF_IssueAndListing 
    where IssueState = 3 order by InitialInfoPublDate)
    union
    (select InnerCode,DATE_ADD(IssueEndDate,interval 1 day) StartDate,EstablishmentDate EndDate,
    case when DATE_ADD(IssueEndDate,interval 1 day) <= CURDATE() and (EstablishmentDate is null or EstablishmentDate > CURDATE()) 
    then 1 else 0 end as IfEffected,102413 as FundTag from MF_IssueAndListing 
    where IssueState = 3 order by InitialInfoPublDate)
    union
    (select InnerCode,StartDate,EndDate,IfExecuted IfEffected,102414 as FundTag  from jywinnet.MFE_FundTypeChangeII 
    where FundType = 183020 order by StartDate)
    union
    (select InnerCode,StartDate,EndDate,IfExecuted IfEffected,102415 as FundTag from jywinnet.MFE_FundTypeChangeII 
    where left(FundType,4) = 1810 order by StartDate)
    union
    (select InnerCode,StartDate,EndDate,IfExecuted IfEffected,102416 as FundTag from jywinnet.MFE_FundTypeChangeII 
    where left(FundType,4) = 1820 order by StartDate)
    union
    (select InnerCode,StartDate,EndDate,IfExecuted IfEffected,102417 as FundTag from jywinnet.MFE_FundTypeChangeII 
    where FundType = 183010 order by StartDate)
    """
    df = pd.read_sql(sql, engine)

    DbHandleUtil.save('SHZQ_FundTagChange', df, 'jywinnet', False,
                      ext_sql="""delete from SHZQ_FundTagChange where left(FundTag,4) = 1024 """)


if __name__ == '__main__':
    shzq_fundtag_operation_status()
