import numpy as np
import pandas as pd
from app.utils import *
from app.common.log import logger


def get_pf_index_category():
    index_codes = ['PF000001', 'PF000002', 'PF000003', 'PF000004', 'PF000005', 'PF000006', 'PF000007', 'PF000008',
                   'PF000009', 'PF000010', 'PF000011', 'PF000012', 'PF000013']
    level = np.repeat(1, 13)
    f_code = np.repeat(np.nan, 13)
    index_names = ['上海证券-私募市场指数', '上海证券-私募权益类指数', '上海证券-私募期货与衍生品类指数', '上海证券-私募固定收益类指数',
                   '上海证券-私募混合类指数', '上海证券-私募母基金指数', '上海证券-私募现金管理指数', '上海证券-100亿以上私募指数',
                   '上海证券-50-100亿私募指数', '上海证券-20-50亿私募指数', '上海证券-10-20亿私募指数', '上海证券-5-10亿私募指数',
                   '上海证券-5亿以下私募指数']
    base_dates = pd.to_datetime(['2016-12-31', '2016-12-31', '2019-12-31', '2021-12-31',
                                 '2019-12-31', '', '',
                                 '', '', '2019-12-31', '2019-12-31', '2018-12-31', '2016-12-31'])
    level_indexes = pd.DataFrame({'index_code': index_codes, 'index_name': index_names,
                                  'base_date': base_dates, 'type': level})
    engine = DbUtil.get_engine('priv_fund')
    level_indexes.to_sql('pf_index_category', engine, if_exists='append', index=False)

    index_codes = ['PF100001', 'PF100002', 'PF100003', 'PF100004', 'PF100005',
                   ]
    level = np.repeat(2, 5)

    index_names = ['上海证券-私募高波动指数', '上海证券-私募较高波动指数', '上海证券-私募中等波动指数',
                   '上海证券-私募较低波动指数', '上海证券-私募低波动指数', ]

    base_dates = pd.to_datetime(['2016-12-31', '2016-12-31', '2016-12-31', '2016-12-31', '2018-12-31',
                                 ])

    level_indexes = pd.DataFrame({'index_code': index_codes, 'index_name': index_names,
                                  'base_date': base_dates, 'type': level})
    engine = DbUtil.get_engine('priv_fund')
    level_indexes.to_sql('pf_index_category', engine, if_exists='append', index=False)

    index_codes = ['PF200001', 'PF200002', 'PF200003', 'PF200004', 'PF200005', 'PF200006', 'PF200007',
                   'PF200008', 'PF200009', 'PF200010', 'PF200011', 'PF200012', 'PF200013', 'PF200014',
                   'PF200015', 'PF200016', 'PF200017', 'PF200018', 'PF200019', 'PF200020', 'PF200021',
                   'PF200022', 'PF200023', 'PF200024', 'PF200025', 'PF200026', 'PF200027', 'PF200028',
                   ]
    level = np.repeat(3, 28)
    f_code = [1010, 101010, 101011, 101012, 10101310,
              10101311, 10101312, 101013, 101110, 101210,
              101310, 111010, 111011, 1111, 111110,
              111111, 111112, 111113, 111114, 1210,
              1211, 121110, 121111, 1212, 1213,
              1310, 1311, 1410]

    index_names = ['上海证券-私募股票多头策略指数', '上海证券-私募主观选股策略指数', '上海证券-私募量化选股策略指数',
                   '上海证券-私募事件驱动策略指数', '上海证券-私募300指增策略指数', '上海证券-私募500指增策略指数',
                   '上海证券-私募1000指增策略指数', '上海证券-私募指增策略指数', '上海证券-私募股票多空策略指数',
                   '上海证券-私募股票市场中性策略指数', '上海证券-私募股票T0策略指数', '上海证券-私募管理期货策略指数',
                   '上海证券-私募非套利期权策略指数', '上海证券-私募套利策略指数',
                   '上海证券-私募期货套利策略指数', '上海证券-私募可转债套利策略指数', '上海证券-私募期权套利策略指数',
                   '上海证券-私募ETF套利策略指数', '上海证券-私募套利复合策略指数', '上海证券-私募纯债策略指数',
                   '上海证券-私募强债策略指数', '上海证券-私募偏债股混策略指数', '上海证券-私募其他强债策略指数',
                   '上海证券-私募可转债策略指数', '上海证券-私募债券复合策略指数',
                   '上海证券-私募宏观策略指数', '上海证券-私募多策略指数', '上海证券-私募组合基金指数',
                   ]

    base_dates = pd.to_datetime(['2016-12-31', '2016-12-31', '2021-12-31', '', '',
                                 '2022-12-31', '2022-12-31', '2021-12-31', '2022-12-31', '2022-12-31',
                                 '', '2021-12-31', '', '2023-12-31', '',
                                 '', '', '', '', '2023-12-31',
                                 '', '', '', '2024-12-31', '',
                                 '2025-12-31', '2020-12-31', '2024-12-31'])

    level_indexes = pd.DataFrame({'index_code': index_codes, 'index_name': index_names,
                                  'base_date': base_dates, 'type': level, 's_code': f_code})
    engine = DbUtil.get_engine('priv_fund')
    level_indexes.to_sql('pf_index_category', engine, if_exists='append', index=False)

    index_codes = [f"PF{300001 + i:06d}" for i in range(168)]

    level = np.repeat(4, 168)

    index_names = [
        '上海证券-100亿以上私募股票多头策略指数', '上海证券-50-100亿私募股票多头策略指数', '上海证券-20-50亿私募股票多头策略指数',
        '上海证券-10-20亿私募股票多头策略指数', '上海证券-5-10亿私募股票多头策略指数', '上海证券-5亿以下私募股票多头策略指数',
        '上海证券-100亿以上私募主观选股策略指数', '上海证券-50-100亿私募主观选股策略指数', '上海证券-20-50亿私募主观选股策略指数',
        '上海证券-10-20亿私募主观选股策略指数', '上海证券-5-10亿私募主观选股策略指数', '上海证券-5亿以下私募主观选股策略指数',
        '上海证券-100亿以上私募量化选股策略指数', '上海证券-50-100亿私募量化选股策略指数', '上海证券-20-50亿私募量化选股策略指数',
        '上海证券-10-20亿私募量化选股策略指数', '上海证券-5-10亿私募量化选股策略指数', '上海证券-5亿以下私募量化选股策略指数',
        '上海证券-100亿以上私募事件驱动策略指数', '上海证券-50-100亿私募事件驱动策略指数', '上海证券-20-50亿私募事件驱动策略指数',
        '上海证券-10-20亿私募事件驱动策略指数', '上海证券-5-10亿私募事件驱动策略指数', '上海证券-5亿以下私募事件驱动策略指数',
        '上海证券-100亿以上私募300指增策略指数', '上海证券-50-100亿私募300指增策略指数', '上海证券-20-50亿私募300指增策略指数',
        '上海证券-10-20亿私募300指增策略指数', '上海证券-5-10亿私募300指增策略指数', '上海证券-5亿以下私募300指增策略指数',
        '上海证券-100亿以上私募500指增策略指数', '上海证券-50-100亿私募500指增策略指数', '上海证券-20-50亿私募500指增策略指数',
        '上海证券-10-20亿私募500指增策略指数', '上海证券-5-10亿私募500指增策略指数', '上海证券-5亿以下私募500指增策略指数',
        '上海证券-100亿以上私募1000指增策略指数', '上海证券-50-100亿私募1000指增策略指数', '上海证券-20-50亿私募1000指增策略指数',
        '上海证券-10-20亿私募1000指增策略指数', '上海证券-5-10亿私募1000指增策略指数', '上海证券-5亿以下私募1000指增策略指数',
        '上海证券-100亿以上私募指增策略指数', '上海证券-50-100亿私募指增策略指数', '上海证券-20-50亿私募指增策略指数',
        '上海证券-10-20亿私募指增策略指数', '上海证券-5-10亿私募指增策略指数', '上海证券-5亿以下私募指增策略指数',
        '上海证券-100亿以上私募股票多空策略指数', '上海证券-50-100亿私募股票多空策略指数', '上海证券-20-50亿私募股票多空策略指数',
        '上海证券-10-20亿私募股票多空策略指数', '上海证券-5-10亿私募股票多空策略指数', '上海证券-5亿以下私募股票多空策略指数',
        '上海证券-100亿以上私募股票市场中性策略指数', '上海证券-50-100亿私募股票市场中性策略指数', '上海证券-20-50亿私募股票市场中性策略指数',
        '上海证券-10-20亿私募股票市场中性策略指数', '上海证券-5-10亿私募股票市场中性策略指数', '上海证券-5亿以下私募股票市场中性策略指数',
        '上海证券-100亿以上私募股票T0策略指数', '上海证券-50-100亿私募股票T0策略指数', '上海证券-20-50亿私募股票T0策略指数',
        '上海证券-10-20亿私募股票T0策略指数', '上海证券-5-10亿私募股票T0策略指数', '上海证券-5亿以下私募股票T0策略指数',
        '上海证券-100亿以上私募管理期货策略指数', '上海证券-50-100亿私募管理期货策略指数', '上海证券-20-50亿私募管理期货策略指数',
        '上海证券-10-20亿私募管理期货策略指数', '上海证券-5-10亿私募管理期货策略指数', '上海证券-5亿以下私募管理期货策略指数',
        '上海证券-100亿以上私募非套利期权策略指数', '上海证券-50-100亿私募非套利期权策略指数', '上海证券-20-50亿私募非套利期权策略指数',
        '上海证券-10-20亿私募非套利期权策略指数', '上海证券-5-10亿私募非套利期权策略指数', '上海证券-5亿以下私募非套利期权策略指数',
        '上海证券-100亿以上私募套利策略指数', '上海证券-50-100亿私募套利策略指数', '上海证券-20-50亿私募套利策略指数',
        '上海证券-10-20亿私募套利策略指数', '上海证券-5-10亿私募套利策略指数', '上海证券-5亿以下私募套利策略指数',
        '上海证券-100亿以上私募期货套利策略指数', '上海证券-50-100亿私募期货套利策略指数', '上海证券-20-50亿私募期货套利策略指数',
        '上海证券-10-20亿私募期货套利策略指数', '上海证券-5-10亿私募期货套利策略指数', '上海证券-5亿以下私募期货套利策略指数',
        '上海证券-100亿以上私募可转债套利策略指数', '上海证券-50-100亿私募可转债套利策略指数', '上海证券-20-50亿私募可转债套利策略指数',
        '上海证券-10-20亿私募可转债套利策略指数', '上海证券-5-10亿私募可转债套利策略指数', '上海证券-5亿以下私募可转债套利策略指数',
        '上海证券-100亿以上私募期权套利策略指数', '上海证券-50-100亿私募期权套利策略指数', '上海证券-20-50亿私募期权套利策略指数',
        '上海证券-10-20亿私募期权套利策略指数', '上海证券-5-10亿私募期权套利策略指数', '上海证券-5亿以下私募期权套利策略指数',
        '上海证券-100亿以上私募ETF套利策略指数', '上海证券-50-100亿私募ETF套利策略指数', '上海证券-20-50亿私募ETF套利策略指数',
        '上海证券-10-20亿私募ETF套利策略指数', '上海证券-5-10亿私募ETF套利策略指数', '上海证券-5亿以下私募ETF套利策略指数',
        '上海证券-100亿以上私募套利复合策略指数', '上海证券-50-100亿私募套利复合策略指数', '上海证券-20-50亿私募套利复合策略指数',
        '上海证券-10-20亿私募套利复合策略指数', '上海证券-5-10亿私募套利复合策略指数', '上海证券-5亿以下私募套利复合策略指数',
        '上海证券-100亿以上私募纯债策略指数', '上海证券-50-100亿私募纯债策略指数', '上海证券-20-50亿私募纯债策略指数',
        '上海证券-10-20亿私募纯债策略指数', '上海证券-5-10亿私募纯债策略指数', '上海证券-5亿以下私募纯债策略指数',
        '上海证券-100亿以上私募强债策略指数', '上海证券-50-100亿私募强债策略指数', '上海证券-20-50亿私募强债策略指数',
        '上海证券-10-20亿私募强债策略指数', '上海证券-5-10亿私募强债策略指数', '上海证券-5亿以下私募强债策略指数',
        '上海证券-100亿以上私募偏债股混策略指数', '上海证券-50-100亿私募偏债股混策略指数', '上海证券-20-50亿私募偏债股混策略指数',
        '上海证券-10-20亿私募偏债股混策略指数', '上海证券-5-10亿私募偏债股混策略指数', '上海证券-5亿以下私募偏债股混策略指数',
        '上海证券-100亿以上私募其他强债策略指数', '上海证券-50-100亿私募其他强债策略指数', '上海证券-20-50亿私募其他强债策略指数',
        '上海证券-10-20亿私募其他强债策略指数', '上海证券-5-10亿私募其他强债策略指数', '上海证券-5亿以下私募其他强债策略指数',
        '上海证券-100亿以上私募可转债策略指数', '上海证券-50-100亿私募可转债策略指数', '上海证券-20-50亿私募可转债策略指数',
        '上海证券-10-20亿私募可转债策略指数', '上海证券-5-10亿私募可转债策略指数', '上海证券-5亿以下私募可转债策略指数',
        '上海证券-100亿以上私募债券复合策略指数', '上海证券-50-100亿私募债券复合策略指数', '上海证券-20-50亿私募债券复合策略指数',
        '上海证券-10-20亿私募债券复合策略指数', '上海证券-5-10亿私募债券复合策略指数', '上海证券-5亿以下私募债券复合策略指数',
        '上海证券-100亿以上私募宏观策略指数', '上海证券-50-100亿私募宏观策略指数', '上海证券-20-50亿私募宏观策略指数',
        '上海证券-10-20亿私募宏观策略指数', '上海证券-5-10亿私募宏观策略指数', '上海证券-5亿以下私募宏观策略指数',
        '上海证券-100亿以上私募多策略指数', '上海证券-50-100亿私募多策略指数', '上海证券-20-50亿私募多策略指数',
        '上海证券-10-20亿私募多策略指数', '上海证券-5-10亿私募多策略指数', '上海证券-5亿以下私募多策略指数',
        '上海证券-100亿以上私募组合基金指数', '上海证券-50-100亿私募组合基金指数', '上海证券-20-50亿私募组合基金指数',
        '上海证券-10-20亿私募组合基金指数', '上海证券-5-10亿私募组合基金指数', '上海证券-5亿以下私募组合基金指数'
    ]

    base_dates = pd.to_datetime(['', '', '2019-12-31', '2024-12-31', '2021-12-31', '2017-12-31',
                                 '', '', '', '', '2023-12-31', '2017-12-31',
                                 '', '', '', '', '', '2023-12-31',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '2022-12-31',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '2021-12-31',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '',
                                 '', '', '', '', '', '2023-12-31',
                                 '', '', '', '', '', '',
                                 ])

    level_indexes = pd.DataFrame({'index_code': index_codes, 'index_name': index_names,
                                  'base_date': base_dates, 'type': level})
    engine = DbUtil.get_engine('priv_fund')
    level_indexes.to_sql('pf_index_category', engine, if_exists='append', index=False)

    index_codes = [f"PF{310001 + i:06d}" for i in range(140)]

    level = np.repeat(4, 140)

    index_names = [
        '上海证券-私募高波动股票多头策略指数', '上海证券-私募较高波动股票多头策略指数', '上海证券-私募中等波动股票多头策略指数',
        '上海证券-私募较低波动股票多头策略指数', '上海证券-私募低波动股票多头策略指数',
        '上海证券-私募高波动主观选股策略指数', '上海证券-私募较高波动主观选股策略指数', '上海证券-私募中等波动主观选股策略指数',
        '上海证券-私募较低波动主观选股策略指数', '上海证券-私募低波动主观选股策略指数',
        '上海证券-私募高波动量化选股策略指数', '上海证券-私募较高波动量化选股策略指数', '上海证券-私募中等波动量化选股策略指数',
        '上海证券-私募较低波动量化选股策略指数', '上海证券-私募低波动量化选股策略指数',
        '上海证券-私募高波动事件驱动策略指数', '上海证券-私募较高波动事件驱动策略指数', '上海证券-私募中等波动事件驱动策略指数',
        '上海证券-私募较低波动事件驱动策略指数', '上海证券-私募低波动事件驱动策略指数',
        '上海证券-私募高波动300指增策略指数', '上海证券-私募较高波动300指增策略指数', '上海证券-私募中等波动300指增策略指数',
        '上海证券-私募较低波动300指增策略指数', '上海证券-私募低波动300指增策略指数',
        '上海证券-私募高波动500指增策略指数', '上海证券-私募较高波动500指增策略指数', '上海证券-私募中等波动500指增策略指数',
        '上海证券-私募较低波动500指增策略指数', '上海证券-私募低波动500指增策略指数',
        '上海证券-私募高波动1000指增策略指数', '上海证券-私募较高波动1000指增策略指数', '上海证券-私募中等波动1000指增策略指数',
        '上海证券-私募较低波动1000指增策略指数', '上海证券-私募低波动1000指增策略指数',
        '上海证券-私募高波动指增策略指数', '上海证券-私募较高波动指增策略指数', '上海证券-私募中等波动指增策略指数',
        '上海证券-私募较低波动指增策略指数', '上海证券-私募低波动指增策略指数',
        '上海证券-私募高波动股票多空策略指数', '上海证券-私募较高波动股票多空策略指数', '上海证券-私募中等波动股票多空策略指数',
        '上海证券-私募较低波动股票多空策略指数', '上海证券-私募低波动股票多空策略指数',
        '上海证券-私募高波动股票市场中性策略指数', '上海证券-私募较高波动股票市场中性策略指数', '上海证券-私募中等波动股票市场中性策略指数',
        '上海证券-私募较低波动股票市场中性策略指数', '上海证券-私募低波动股票市场中性策略指数',
        '上海证券-私募高波动股票T0策略指数', '上海证券-私募较高波动股票T0策略指数', '上海证券-私募中等波动股票T0策略指数',
        '上海证券-私募较低波动股票T0策略指数', '上海证券-私募低波动股票T0策略指数',
        '上海证券-私募高波动管理期货策略指数', '上海证券-私募较高波动管理期货策略指数', '上海证券-私募中等波动管理期货策略指数',
        '上海证券-私募较低波动管理期货策略指数', '上海证券-私募低波动管理期货策略指数',
        '上海证券-私募高波动非套利期权策略指数', '上海证券-私募较高波动非套利期权策略指数', '上海证券-私募中等波动非套利期权策略指数',
        '上海证券-私募较低波动非套利期权策略指数', '上海证券-私募低波动非套利期权策略指数',
        '上海证券-私募高波动套利策略指数', '上海证券-私募较高波动套利策略指数', '上海证券-私募中等波动套利策略指数',
        '上海证券-私募较低波动套利策略指数', '上海证券-私募低波动套利策略指数',
        '上海证券-私募高波动期货套利策略指数', '上海证券-私募较高波动期货套利策略指数', '上海证券-私募中等波动期货套利策略指数',
        '上海证券-私募较低波动期货套利策略指数', '上海证券-私募低波动期货套利策略指数',
        '上海证券-私募高波动可转债套利策略指数', '上海证券-私募较高波动可转债套利策略指数', '上海证券-私募中等波动可转债套利策略指数',
        '上海证券-私募较低波动可转债套利策略指数', '上海证券-私募低波动可转债套利策略指数',
        '上海证券-私募高波动期权套利策略指数', '上海证券-私募较高波动期权套利策略指数', '上海证券-私募中等波动期权套利策略指数',
        '上海证券-私募较低波动期权套利策略指数', '上海证券-私募低波动期权套利策略指数',
        '上海证券-私募高波动ETF套利策略指数', '上海证券-私募较高波动ETF套利策略指数', '上海证券-私募中等波动ETF套利策略指数',
        '上海证券-私募较低波动ETF套利策略指数', '上海证券-私募低波动ETF套利策略指数',
        '上海证券-私募高波动套利复合策略指数', '上海证券-私募较高波动套利复合策略指数', '上海证券-私募中等波动套利复合策略指数',
        '上海证券-私募较低波动套利复合策略指数', '上海证券-私募低波动套利复合策略指数',
        '上海证券-私募高波动纯债策略指数', '上海证券-私募较高波动纯债策略指数', '上海证券-私募中等波动纯债策略指数',
        '上海证券-私募较低波动纯债策略指数', '上海证券-私募低波动纯债策略指数',
        '上海证券-私募高波动强债策略指数', '上海证券-私募较高波动强债策略指数', '上海证券-私募中等波动强债策略指数',
        '上海证券-私募较低波动强债策略指数', '上海证券-私募低波动强债策略指数',
        '上海证券-私募高波动偏债股混策略指数', '上海证券-私募较高波动偏债股混策略指数', '上海证券-私募中等波动偏债股混策略指数',
        '上海证券-私募较低波动偏债股混策略指数', '上海证券-私募低波动偏债股混策略指数',
        '上海证券-私募高波动其他强债策略指数', '上海证券-私募较高波动其他强债策略指数', '上海证券-私募中等波动其他强债策略指数',
        '上海证券-私募较低波动其他强债策略指数', '上海证券-私募低波动其他强债策略指数',
        '上海证券-私募高波动可转债策略指数', '上海证券-私募较高波动可转债策略指数', '上海证券-私募中等波动可转债策略指数',
        '上海证券-私募较低波动可转债策略指数', '上海证券-私募低波动可转债策略指数',
        '上海证券-私募高波动债券复合策略指数', '上海证券-私募较高波动债券复合策略指数', '上海证券-私募中等波动债券复合策略指数',
        '上海证券-私募较低波动债券复合策略指数', '上海证券-私募低波动债券复合策略指数',
        '上海证券-私募高波动宏观策略指数', '上海证券-私募较高波动宏观策略指数', '上海证券-私募中等波动宏观策略指数',
        '上海证券-私募较低波动宏观策略指数', '上海证券-私募低波动宏观策略指数',
        '上海证券-私募高波动多策略指数', '上海证券-私募较高波动多策略指数', '上海证券-私募中等波动多策略指数',
        '上海证券-私募较低波动多策略指数', '上海证券-私募低波动多策略指数',
        '上海证券-私募高波动组合基金指数', '上海证券-私募较高波动组合基金指数', '上海证券-私募中等波动组合基金指数',
        '上海证券-私募较低波动组合基金指数', '上海证券-私募低波动组合基金指数'
    ]

    base_dates = pd.to_datetime(['2017-12-31', '2016-12-31', '2016-12-31', '2017-12-31', '2021-12-31',
                                 '2018-12-31', '2017-12-31', '2017-12-31', '2018-12-31', '',
                                 '', '2022-12-31', '2022-12-31', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '2022-12-31', '', '',
                                 '', '2023-12-31', '2023-12-31', '', '',
                                 '', '2022-12-31', '2021-12-31', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '2022-12-31',
                                 '', '', '', '', '',
                                 '', '', '2022-12-31', '2021-12-31', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '', '', '',
                                 '', '', '2021-12-31', '2021-12-31', '',
                                 '', '', '', '', '',
                                 ])

    level_indexes = pd.DataFrame({'index_code': index_codes, 'index_name': index_names,
                                  'base_date': base_dates, 'type': level})
    engine = DbUtil.get_engine('priv_fund')
    level_indexes.to_sql('pf_index_category', engine, if_exists='append', index=False)


def get_pf_index_base_date():
    engine = DbUtil.get_engine('priv_fund')

    sql_del = """
    update pf_index_category set base_date = null 
    """
    with engine.connect() as conn:
        conn.execute(sql_del)
    logger.info(f'pf_index_category base_date delete')

    query = """
    select index_code, type, s1_code, s2_code from pf_index_category order by index_code
    """
    indexes = pd.read_sql(query, engine)

    today = pd.to_datetime(pd.to_datetime('today').date())
    index_codes = indexes['index_code'].tolist()
    types = indexes['type'].tolist()
    s1_codes = indexes['s1_code'].tolist()
    s2_codes = indexes['s2_code'].tolist()

    for i in np.arange(len(indexes)):
        index_code = index_codes[i]
        logger.info(index_code)
        level = types[i]
        s1_code = s1_codes[i]
        s2_code = s2_codes[i]

        if index_code == 'PF000001':
            query = """
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 1 and 10 <= s1_code <= 99:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.asset_type_code = {s1_code}
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 1 and 0 <= s1_code <= 9:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {s1_code}
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 2:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {s1_code}
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 3 and len(str(int(s1_code))) == 4:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.type_code_level1 = {s1_code}
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 3 and len(str(int(s1_code))) == 6:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.type_code_level2 = {s1_code}
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 3 and len(str(int(s1_code))) == 8:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_strategy_type_change c on a.inner_code = c.innercode and c.type_code_level3 = {s1_code}
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 4 and len(str(int(s2_code))) == 4:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level1 = {s2_code}        
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 4 and len(str(int(s2_code))) == 6:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level2 = {s2_code}        
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 4 and len(str(int(s2_code))) == 8:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join ppw.PVN_COMPANY_FUNDTYPE_SCALE_RANGE c on a.trust_id = c.company_id and c.fundscale_range = {s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level3 = {s2_code}        
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 5 and len(str(int(s2_code))) == 4:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level1 = {s2_code}        
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 5 and len(str(int(s2_code))) == 6:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level2 = {s2_code}        
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        elif level == 5 and len(str(int(s2_code))) == 8:
            query = f"""
            select a.trust_id,STR_TO_DATE(CONCAT(YEAR(DATE_ADD(min(b.date),INTERVAL 3 month)), '-12-31'), '%Y-%m-%d') date  
            from pf_fund_info a
            join 
            (select b.innercode,greatest(a.inception_date,b.date) date from pf_fund_info a
            join (SELECT t.*
            FROM pf_weekly_ret t
            JOIN (
                SELECT innercode, MIN(date) AS min_date
                FROM pf_weekly_ret where source = 3
                GROUP BY innercode
            ) AS sub
            ON t.innercode = sub.innercode AND t.date = sub.min_date) b on a.inner_code = b.innercode) b
            on a.inner_code = b.innercode
            join pf_vol_type_change c on a.inner_code = c.innercode and c.type_code = {s1_code}
            join pf_strategy_type_change d on a.inner_code = d.innercode and d.type_code_level3 = {s2_code}        
            where a.nav_data_freq in (1,2)
            group by a.trust_id
            order by min(b.date)
            """
        base_date = pd.read_sql(query, DbUtil.get_conn('priv_fund'))
        base_date = base_date['date'].iloc[9] if len(base_date) >= 10 else None
        logger.info(base_date)
        if base_date is not None:
            sql_update = f"""
            update pf_index_category set base_date = '{base_date}' where index_code = '{index_code}'
            """
        else:
            sql_update = f"""
            update pf_index_category set base_date = null where index_code = '{index_code}'
            """
        with engine.connect() as conn:
            conn.execute(sql_update)
        logger.info(f'pf_index_category base_date update')


if __name__ == '__main__':
    # get_pf_index_category()
    get_pf_index_base_date()

