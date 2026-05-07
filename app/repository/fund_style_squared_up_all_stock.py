import pandas as pd
from app.utils import *

def sync_fund_style_squuare_lable(**kwargs):
    if 'current_date' in kwargs:
        end_date = kwargs['current_date']
    else:
        end_date = pd.to_datetime('today').strftime("%Y-%m-%d")

    query = f"""
            select distinct t.InnerCode, t.SecuCode, t.Style
            from zhijunfund.fund_style_squared_up_all_stock t
            inner join
                (select distinct InnerCode, EndDate, max(Ratio) max_ratio
                from zhijunfund.fund_style_squared_up_all_stock
                where EndDate =
                      (
                        select max(EndDate)
                        from zhijunfund.fund_style_squared_up_all_stock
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


def get_latest_fund_stock_style_date(port_type):
    try:
        if port_type == 0:
            query = """
            select max(EndDate) end_date
            from fund_style_squared_up
            """
        else:
            query = """
            select max(EndDate) end_date
            from fund_style_squared_up_all_stock
            """
        data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
        data = data.dropna()
        return data
    finally:
        pass

def get_stock_all_fund_style_label(start_time):
    query = """
    select distinct MainCode as maincode,Style as style,EndDate as report_date,Ratio ratio
    from fund_style_squared_up_all_stock where 
        date_format(EndDate, '%c-%e') in ('6-30','12-31') 
        and EndDate >= '{}' 
    """.format(start_time)
    data = pd.read_sql(query, DbUtil.get_conn('zhijunfund'))
    return data


if __name__ == '__main__':
    mic = sync_fund_style_squuare_lable()
    pass
