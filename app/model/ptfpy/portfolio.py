from .exceptions import SetRateError, SchemaTypeError
from .schema import Schema
import pandas as pd
import numpy as np
from collections import OrderedDict
from datetime import datetime
import warnings


"""
Note: all date-related info should be interpreted as at the end of that date!
"""


class BasePortfolio:
    """
    Value-based portfolio for a single period.
    
    BasePortfolio class is value-based so that it's general enough to 
    include perfectly hedged (zero net value) portfolios.
    """
    def __init__(self, 
                 data: pd.DataFrame, 
                 start: str, 
                 end: str, 
                 asset_list: list, 
                 asset_nv: list, 
                 deposite_rate: float=0, 
                 lending_rate: float=0, 
                 rebalance=False, 
                 silent=False, 
                 verbose=False
                ):
        if 'CASH' in data.columns:
            raise RuntimeError("'CASH' is a reserved ticker for PTFPY.")
        self._start = start
        self._end = end
        self._asset_list = asset_list
        self._asset_nv = asset_nv
        self._weights = [i / sum(asset_nv) if sum(asset_nv) != 0 else i * np.inf for i in asset_nv]
        self._initial_value = sum(asset_nv)
        self._deposite_rate = deposite_rate
        self._lending_rate = lending_rate
        self.rebalance = rebalance
        self.silent = silent
        self.verbose = verbose
        
        # DataFrame query via square brackets creates a copy automatically. 
        # The explicit copy() here is to supress the SettingWithCopyWarning.
        self._asset_ret_base = data[(data.index <= self._end) & (data.index > self._start)].copy()
        if 'CASH' in self._asset_list:
            if self._weights[self._asset_list.index('CASH')] > 0:
                self._asset_ret_base['CASH'] = self._deposite_rate
            else:
                self._asset_ret_base['CASH'] = self._lending_rate
                
        try:
            self._asset_ret_base = self._asset_ret_base[self._asset_list]
        except KeyError as e:
            raise RuntimeError(f"asset {e} not found")

        if self._asset_ret_base.isnull().any().any():
            if not self.silent:
                warnings.warn(f"""Missing values encoutered in 
                    {', '.join(self._asset_ret_base.columns[self._asset_ret_base.isnull().any()].tolist())} 
                    between {self._start} and {self._end}. Filled with zeros.""")
            self._asset_ret_base = self._asset_ret_base.fillna(0)
        
    @property
    def deposite_rate(self):
        return self._deposite_rate
    
    @deposite_rate.setter
    def deposite_rate(self, value):
        raise SetRateError("deposite rate must be set at initiation")
        
    @property
    def lending_rate(self):
        return self._lending_rate
    
    @lending_rate.setter
    def lending_rate(self, value):
        raise SetRateError("lending rate must be set at initiation")
    
    def get_ptf_rets(self):
        if self.rebalance:
            self._ret = self._asset_ret_base @ self._weights
            self._weights = np.array([self._weights] * (self._ret.shape[0] + 1))
            
            self._weights = pd.DataFrame(data=self._weights, 
                                         index=self._ret.index.insert(0, pd.to_datetime(self._start)), 
                                         columns=self._asset_list)
            
            # portfolio net values (cumulative returns)
            initial = pd.Series(data=self._initial_value, 
                                index=[self._start])
            self._nv = self._ret.add(1).cumprod() * self._initial_value
            self._nv = pd.concat([initial, self._nv])
            # portfolio components' net value
            # Note: when rebalance=True, asset_nv is after the effect of rebalancing
            self._asset_nv = self._weights.mul(self._nv, axis=0)
        
        else:
            initial = pd.DataFrame(data=[self._asset_nv], 
                                   index=[self._start], 
                                   columns=self._asset_list)
            self._asset_nv = self._asset_ret_base.add(1).cumprod().to_numpy() * initial.to_numpy()
            self._asset_nv = pd.DataFrame(data=self._asset_nv, 
                                          index=self._asset_ret_base.index, 
                                          columns=self._asset_list)
            self._asset_nv = pd.concat([initial, self._asset_nv])
            
            self._nv = self._asset_nv.sum(axis=1)
            self._weights = self._asset_nv.div(self._asset_nv.sum(axis=1), axis=0)
            
            # last day is to be rebalanced
            self._ret = (self._asset_ret_base.to_numpy() * self._weights[:-1].to_numpy()).sum(axis=1)
            self._ret = pd.Series(data=self._ret, 
                                  index=self._asset_ret_base.index)
        
        return self._asset_ret_base
    
    
class Portfolio(Schema, BasePortfolio):
    """
    Note: self.ret and self.asset_ret would always be one row short: that's the initial-day record
    """
    def __init__(self, 
                 data: pd.DataFrame, 
                 schema: OrderedDict, 
                 schema_type: str='weight', 
                 deposite_rate: float=0, 
                 lending_rate: float=0, 
                 price_data=False, 
                 rebalance=False, 
                 accounting='fifo', 
                 silent=False, 
                 verbose=False,  # to be implemented
                ):
        # convention: schema is the original input in OrderedDict; composition is DataFrame with filled records
        assert((rebalance is False) or (rebalance is True and schema_type == 'weight')), \
        "rebalance is only applicable with weight-defined portfolios!"
        assert((schema_type != 'transaction') or (price_data)), \
        "transaction-defined portfolio must have price_data!"
        
        Schema.__init__(self, 
                        schema, 
                        schema_type, 
                        rebalance=rebalance, 
                        accounting=accounting)
        
        if price_data and self.schema_type == 'amount':
            self.data = data.div(data.shift(1)).sub(1).iloc[1:]
            self.price_data = False
            
        elif self.schema_type == 'transaction':
            """
            Rules for asset_nv in transaction-defined portfolios:
            1. all date-related infos are assummed to be at the end of each date as always;

            2. asset_offset is non-zero if transaction price differs from relevant market price,
            regardless whether market price is available on the date of transaction;

            3. if transaction is recorded on a non-trade day, asset_nv is based on the latest market price.
            (in that case, asset_offset is calculated based on market price on the previous trade day)
            TODO: for transactions on non-trade days, send silencable warning messages!
            """
            idx = data.index.get_indexer(self._asset_tp.index, method='ffill')
            self._asset_offset = (data.iloc[idx][self._asset_tp.columns].to_numpy() 
                                 - self._asset_tp) * self._asset_qty
            # price series will not be needed from here on, and will be converted to return series
            self.data = data.div(data.shift(1)).sub(1).iloc[1:]
            self.price_data = False
            
        else:
            self.data = data
            self.price_data = price_data
            
        self.silent = silent
        self.verbose = verbose
        
        if self.schema_type == 'amount':
            self._asset_cf = pd.DataFrame.from_dict(self.schema).T.fillna(0)
            orders = None  # place-holder
        elif self.schema_type == 'transaction':
            """
            Note: Portfolio._asset_cf = Schema._asset_cf + Portfolio._asset_offset !
            """
            self._asset_cf = self._asset_cf.add(self.asset_offset, fill_value=0)
            orders = None  # place-holder
        elif self.schema_type == 'weight':
            """
            initial value for each period
            for weight-based portfolio, initial value is 1.
            asset_cf of weight-based portfolio is treated later
            """
            initial_value = 1
            
        self.ret = pd.Series(dtype='float64')
        self._asset_ret = pd.DataFrame()
        self.nv = pd.Series(dtype='float64')
        self.asset_nv = pd.DataFrame()
        
        """
        TODO:
        the end till today() is not needed here, or could be delegated to Schema()
        """
        for start, end in zip(list(self.schema.keys()), 
                              list(self.schema.keys())[1:] + [datetime.today()]):
            if not self.schema[start]:  # end mark
                break
                
            if self.schema_type in ('amount', 'transaction'):
                if orders is None:
                    orders = self._asset_cf.loc[start].to_dict()
                orders = {k: v for k, v in orders.items() if v != 0}  # keep only open positions
                asset_list = list(orders.keys())
                asset_nv = list(orders.values())
            elif self.schema_type == 'weight':
                asset_list = list(self.schema[start].keys())
                # code_list = self.data.columns
                # asset_list = list(set(asset_list) & set(code_list))
                asset_nv = [i * initial_value for i in list(self.schema[start].values())]
                
            BasePortfolio.__init__(self,
                                   self.data,
                                   start, 
                                   end, 
                                   asset_list, 
                                   asset_nv, 
                                   deposite_rate=0, 
                                   lending_rate=0, 
                                   rebalance=self.rebalance,
                                   silent=self.silent,
                                   verbose=self.verbose)
            
            self.get_ptf_rets()
            self._asset_ret = pd.concat([self._asset_ret, self._asset_ret_base])
            self.asset_nv = pd.concat([self.asset_nv, self._asset_nv]).fillna(0)
            
            # the last-day nv of the previous period is the initial value of the next
            initial_value = self._asset_nv.sum(axis=1)[-1]
            
            if self.schema_type in ('amount', 'transaction'):
                orders = pd.concat([self._asset_nv.iloc[-1], self._asset_cf.loc[end]], 
                                    axis=1).fillna(0).sum(axis=1).to_dict()
        
        # there are overlappings between consecutive periods, always keep the one at the beginning of each period
        # Note: this is when the date in schema is a trading day. if it's not, this is treated in return_decomp()
        self.asset_nv = self.asset_nv[~self.asset_nv.index.duplicated(keep='last')]
        
        # fill returns on non-trading days with 0s
        self._asset_ret = self._asset_ret.reindex(self.asset_nv.index, fill_value=0)
        
        if self.schema_type == 'weight':
            self._asset_cf = self.asset_nv - self._asset_ret.fillna(0).add(1) * self.asset_nv.shift(1, fill_value=0)

        self.nv = self.asset_nv.sum(axis=1)
        self.ret = ((self.nv
                     - self._asset_cf.sum(axis=1).reindex(self.nv.index, fill_value=0)) \
                    / self.nv.shift(1)).sub(1).iloc[1:]#.round(8)
            
    def __repr__(self):
        # would rather have schema along with rebalance than composition, which is too detailed and derived
        # if use orient='index', dates with empty dict will be discarded.
        return pd.DataFrame.from_dict(self.schema).T.fillna(0).to_string(max_cols=7)
    
    @property
    def composition(self):
        return self.asset_nv.div(self.nv, axis=0)
    
    @property
    def asset_cf(self):
        if self.schema_type == 'amount':
            return self._asset_cf.reindex(self.asset_nv.index, fill_value=0)
        elif self.schema_type == 'transaction':
            """
            consider raising some warning regarding the fact asset_cf for transaction-schema
            Also, globally, consider returning the original asset_cf w/o reindex and fill_value!
            """
            return self._asset_cf.reindex(self.asset_nv.index, fill_value=0)
        else:
            """
            cf is important for ratio-based ptfs for purposes like calculating transaction costs or turnover
            """
            return self._asset_cf
        
    @property
    def asset_ret(self):
        # first date is initialization and is thus dropped
        return self._asset_ret.iloc[1:]
    
    @property
    def asset_cost(self):
        if self.schema_type == 'amount':
            return
        else:
            raise SchemaTypeError("Cannot determine costs for ratio-based portfolios.")
            
    @property
    def asset_qty(self):
        if self.schema_type == 'transaction':
            return self._asset_qty.cumsum().reindex(self.asset_nv.index, method='ffill').fillna(0)
        else:
            raise SchemaTypeError("asset_qty is only applicabable for transaction-defined portfolios.")
            
    @property
    def asset_offset(self):
        if self.schema_type == 'transaction':
            return self._asset_offset
        else:
            raise SchemaTypeError("asset_offset is only applicabable for transaction-defined portfolios.")
            
    @property
    def realized(self):
        if self.schema_type == 'transaction':
            if self.accounting == 'fifo':
                trades = self.fifo() - self._asset_qty
            elif self.accounting == 'lifo':
                trades = self.lifo() - self._asset_qty
            return (trades * self._asset_tp).sum(axis=0)
        else:
            raise SchemaTypeError("realized return is only applicabable for transaction-defined portfolios.")
            
    @property
    def unrealized(self):
        if self.schema_type == 'transaction':
            if self.accounting == 'fifo':
                return self.asset_nv.iloc[-1] - (self.fifo() * self._asset_tp).sum(axis=0)
            elif self.accounting == 'lifo':
                return self.asset_nv.iloc[-1] - (self.lifo() * self._asset_tp).sum(axis=0)
        else:
            raise SchemaTypeError("unrealized return is only applicabable for transaction-defined portfolios.")
    
    def return_decomp(self, cumulative=False):
        """
        return profit/loss for each asset
        """
        # self.asset_nv might have non-trade day records
        ret = self._asset_ret.reindex(self.asset_nv.index, fill_value=0).fillna(0)
        pandl = (self.asset_nv[:-1].to_numpy() * ret[1:].to_numpy()).cumsum(axis=0)
        res = pd.DataFrame(data=pandl,
                           index=self._asset_ret.index[1:], 
                           columns=ret.columns)
        if cumulative:
            return res
        else:
            return res.iloc[-1]
    
    def risk_decomposition(self):
        """
        risk (volatility, historical VaR, etc.) decomposition is only relevant in a single period
        """
        pass
   