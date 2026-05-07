from .accounting import holding_cost, fifo, lifo
from .exceptions import SchemaTypeError
from copy import deepcopy
from collections import OrderedDict
import pandas as pd
import numpy as np


class Schema:
    def __init__(self,
                 schema: OrderedDict, 
                 schema_type: str, 
                 rebalance=False, 
                 accounting='fifo'):
        assert (schema_type in ('transaction', 'weight', 'amount')), \
        "unknown schema_type, only accepts 'transaction', 'weight' or 'amount'"
        assert (accounting in ('fifo', 'lifo')), \
            "unknown accounting method, only accepts 'fifo', 'lifo'"
        
        self.schema = deepcopy(schema)  # at this point, schema must already be ordered!
        self.schema_type = schema_type
        self.rebalance = rebalance
        self.accounting = accounting
        
        if self.schema_type == 'transaction':
            self._asset_tp = {}  # trade price, whose difference from market price will be recorded in asset_offset
            self._asset_qty = {}
            for k, v in self.schema.items():
                self._asset_tp[k] = {i: j[0] for i, j in v.items()}
                self._asset_qty[k] = {i: j[1] for i, j in v.items()}

            self._asset_tp = pd.DataFrame.from_dict(self._asset_tp).T  #.fillna(0)
            self._asset_qty = pd.DataFrame.from_dict(self._asset_qty).T.fillna(0)
            self._asset_cf = (self._asset_tp * self._asset_qty).fillna(0)  # note the underscore
            
        elif self.schema_type == 'weight':
            """
            pre-processing weight schema
            """
            for k, v in self.schema.items():
                if isinstance(v, list):  # default to equally weighted
                    self.schema[k] = dict(zip(self.schema[k], [1 / len(self.schema[k]) for _ in self.schema[k]]))
                else:
                    # fill in with CASH if weights don't add up to 1
                    self.schema[k]['CASH'] = 1 - sum(self.schema[k].values())
                    # remove assets with a weight of 0
                    self.schema[k] = {i: j for i, j in self.schema[k].items() if j != 0}
                    
            # take out potential trailing all-cash periods
            end_mark = None
            for k in reversed(list(self.schema.keys())):  # list() is needed to prevent "OrderedDict mutated" error
                if self.schema[k] == {'CASH': 1}:
                    end_mark = k
                    del self.schema[k]
                else:
                    break
            if end_mark:
                self.schema[end_mark] = {}
        
        elif self.schema_type == 'amount':
            pass
    
    
    @property
    def cost(self):
        """
        costs of current holdings
        """
        if self.schema_type == 'transaction':
            return holding_cost(self.schema, method=self.accounting)
        else:
            raise SchemaTypeError("Cannot determine costs for portfolios not defined by transactions.")
            
    def fifo(self, **kwargs):
        tmp = np.apply_along_axis(fifo, 0, self._asset_qty.to_numpy(), **kwargs)
        return pd.DataFrame(tmp, index=self._asset_qty.index, columns=self._asset_qty.columns)
        
    def lifo(self, **kwargs):
        tmp = np.apply_along_axis(lifo, 0, self._asset_qty.to_numpy(), **kwargs)
        return pd.DataFrame(tmp, index=self._asset_qty.index, columns=self._asset_qty.columns)
    
    def to_transaction(self):
        """
        to be implemented
        Note: from weight to (p, );
        complexity arises because this conversion needs return data first;
        not essential, but if needed, might be better off implemented in Portfolio(), 
        in which case then, this is just asset_cf.
        """
        pass
        