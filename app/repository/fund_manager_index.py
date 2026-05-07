
from app.utils import *
import pandas as pd


def get_manager_index_old(personal_code, manager_type):
    try:
        query = """select TradingDay, Name, manager_index_r, if_fill from fund_manager_index
        where PersonalCode = '%s' and manager_type = '%s' and if_fill = 0 order by TradingDay
        """ % (personal_code, manager_type)
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_max_date_old(personal_code, manager_type):
    try:
        query = """select max(TradingDay) as date from fund_manager_index 
        where PersonalCode = %s and manager_type = %s"""% (str(personal_code), str(manager_type))
        max_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return max_date['date'].iloc[0]
    finally:
        pass


def get_summary_use(personal_code, manager_type):
    try:
        if manager_type < 100:
            query = """select TradingDay, manager_index_r 
            from fund_manager_index where PersonalCode = '%s' and if_fill = 0 
            order by TradingDay
            """ % personal_code
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select TradingDay, NVRDailyGrowthRate manager_index_r
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s
            and ComputeType = 0
            and SpliceClass in %s
            order by TradingDay
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_manager_index(personal_code, manager_type):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """select TradingDay, manager_index_r, if_fill from fund_manager_index
            where PersonalCode = %s and if_fill = 0 order by TradingDay
            """ % (personal_code)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select distinct TradingDay, NVRDailyGrowthRate manager_index_r, IsFilled if_fill
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s 
            and ComputeType = 0
            and SpliceClass in %s
            order by TradingDay
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_max_date(personal_code, manager_type, end_date):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """select max(TradingDay) as date from fund_manager_index 
            where PersonalCode = %s and TradingDay <= '%s'""" % (personal_code, end_date)
            max_date = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select max(TradingDay) as date from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s 
            and ComputeType = 0
            and SpliceClass in %s
            and TradingDay <= '%s'
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'), end_date)
            max_date = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return max_date['date'].iloc[0]
    finally:
        pass


def get_index_date_range(personal_code, manager_type):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """
            select max(TradingDay) max_date, min(TradingDay) min_date
            from fund_manager_index
            where PersonalCode = %s
            """ % (personal_code)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select max(TradingDay) max_date, min(TradingDay) min_date
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s
            and ComputeType = 0
            and SpliceClass in %s
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'))
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data

    finally:
        pass


def get_managers_index(personal_codes, manager_type, start, end):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """
            select TradingDay, PersonalCode, manager_index_r
            from fund_manager_index
            where PersonalCode in %s 
            and TradingDay >= '%s'
            and TradingDay <= '%s'
            """ % (str(tuple(personal_codes)).replace(',)', ')'), start, end)
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select TradingDay, PersonalCode, NVRDailyGrowthRate manager_index_r
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode in %s 
            and TradingDay >= '%s'
            and TradingDay <= '%s'
            and ComputeType = 0
            and SpliceClass in %s
            """ % (str(tuple(personal_codes)).replace(',)', ')'), start, end, str(tuple(splice_class)).replace(',)', ')'))

        data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


# def get_manager_index_by_date(manager_code, start_date, end_date):
#     try:
#         query = """
#         select TradingDay, PersonalCode, manager_index_r
#         from fund_manager_index
#         where PersonalCode = %s
#         and TradingDay >= '%s'
#         and TradingDay <= '%s'
#         order by TradingDay
#         """ % (manager_code, start_date, end_date)
#         data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
#         return data
#
#     finally:
#         pass


def get_manager_index_not_fill(begin):
    try:
        query = """Select PersonalCode, Name ChineseName,
        TradingDay, manager_index_r from fund_manager_index 
        where TradingDay >= '%s' and if_fill = 0
        order by PersonalCode, TradingDay;
        """ % begin
        manager_index = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))

        return manager_index
    finally:
        pass


def get_manager_index_by_date(personal_code, manager_type, start, end):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """select PersonalCode code, TradingDay EndDate, manager_index_r index_return 
            from fund_manager_index
            where PersonalCode = %s and if_fill = 0 
            and TradingDay >= '%s' and TradingDay <= '%s'
            order by TradingDay
            """ % (personal_code, start, end)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select PersonalCode code, TradingDay EndDate, NVRDailyGrowthRate index_return
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s 
            and ComputeType = 0
            and SpliceClass in %s
            and TradingDay >= '%s' 
            and TradingDay <= '%s'
            order by TradingDay
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'), start, end)
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass


def get_manager_index_by_enddate(personal_code, manager_type, end_date):
    try:
        manager_type = int(manager_type)
        if manager_type < 100:
            query = """select TradingDay, manager_index_r, if_fill from fund_manager_index
            where PersonalCode = %s and if_fill = 0 
            and TradingDay <= '%s' order by TradingDay
            """ % (personal_code, end_date)
            data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        else:
            if manager_type == 101:
                splice_class = [1, 10103100]
            elif manager_type == 102:
                splice_class = [2, 10103102]
            elif manager_type == 103:
                splice_class = [3, 10103101]
            elif manager_type == 104:
                splice_class = [10103103]
            elif manager_type == 105:
                splice_class = [10103104]
            elif manager_type == 106:
                splice_class = [10103105]
            elif manager_type == 107:
                splice_class = [10103106]
            elif manager_type == 108:
                splice_class = [10103107]
            elif manager_type == 109:
                splice_class = [10103108]
            else:
                splice_class = [0]
            query = """
            select TradingDay, NVRDailyGrowthRate manager_index_r, IsFilled if_fill
            from SHZQ_FundSpliceNetValue_D
            where PersonalCode = %s 
            and ComputeType = 0
            and SpliceClass in %s
            and TradingDay <= '%s'
            order by TradingDay
            """ % (personal_code, str(tuple(splice_class)).replace(',)', ')'), end_date)
            data = pd.read_sql(query, DbUtil.get_conn('jywinnet'))
        return data
    finally:
        pass





