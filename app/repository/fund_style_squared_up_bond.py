import pandas as pd
from app.utils import *

def get_fund_bond_style_label(**kwargs):
    if 'current_date' in kwargs:
        end_date = kwargs['current_date']
    else:
        end_date = pd.to_datetime('today').strftime("%Y-%m-%d")

    query = f"""
            select distinct t.InnerCode, t.SecuCode, t.Style
            from zhijunfund.fund_style_squared_up_bond t
            inner join
                (select distinct InnerCode, EndDate, max(Ratio) max_ratio
                from zhijunfund.fund_style_squared_up_bond
                where EndDate =
                      (
                        select max(EndDate)
                        from zhijunfund.fund_style_squared_up_bond
                        where EndDate <= '{end_date}'
                      )
                group by InnerCode, EndDate) tmp
            on t.InnerCode = tmp.InnerCode
            and t.EndDate = tmp.EndDate
            and t.Ratio = tmp.max_ratio
            """
    data = pd.read_sql(query, DbUtil.get_conn())
    data = data.drop_duplicates(subset=['InnerCode'])  # in case Ratios for a fund happen to be of the same value

    # for compatibility with the table 'fund_labels'
    data['EndDate'] = pd.to_datetime('today').strftime("%Y-%m-%d")
    data = data.rename(columns={'Style': 'label'})

    return data


def get_fund_latest_bond_style(secucodes):
    try:
        query = """
        select fs.SecuCode secucode, fs.EndDate, fs.Style, fs.Ratio
        from fund_style_squared_up_bond fs
        join 
        (select SecuCode, max(EndDate) EndDate 
        from fund_style_squared_up_bond
        where SecuCode in %s
        group by SecuCode) ed 
        on fs.SecuCode = ed.SecuCode
        and fs.EndDate = ed.EndDate
        where fs.SecuCode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'), str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass


def get_fund_latest_bond_style_by_date(secucodes, end_date):
    try:
        query = """
        select fs.SecuCode secucode, fs.EndDate, fs.Style, fs.Ratio
        from fund_style_squared_up_bond fs
        join 
        (select SecuCode, max(EndDate) EndDate 
        from fund_style_squared_up_bond
        where SecuCode in %s
        and EndDate <= '%s'
        group by SecuCode) ed 
        on fs.SecuCode = ed.SecuCode
        and fs.EndDate = ed.EndDate
        where fs.SecuCode in %s
        """ % (str(tuple(secucodes)).replace(',)', ')'), end_date, str(tuple(secucodes)).replace(',)', ')'))
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        return data
    finally:
        pass

def get_bond_fund_style_label(start_time):
    query = """
    select distinct MainCode as maincode,Style as style,EndDate as report_date,Ratio ratio
    from fund_style_squared_up_bond where date_format(EndDate, '%c-%e') in ('3-31', '6-30', '9-30', '12-31') 
        and EndDate >= '{}'
    """.format(start_time)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data

def get_bond_max_update_time():
    query = """
                   select max(report_date) as update_time
                   from fund_bond_style_label 
                   """
    max_time = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    max_updatetime = str(max_time['update_time'].tolist()[0])

    if max_updatetime == 'None':
        max_updatetime = '2000-01-01'
    else:
        max_updatetime = max_updatetime.split(' ')[0]
    return max_updatetime

if __name__ == '__main__':
    mic = get_bond_max_update_time()
    print(mic)
    pass
