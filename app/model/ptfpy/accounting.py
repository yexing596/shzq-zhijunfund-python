import pandas as pd
import numpy as np
from collections import deque


def holding_cost(schema, method='fifo') -> pd.Series:
    """
    schema: {date: {tickerA: (price, unit)}}
    """
    assert (method in ('fifo', 'lifo')), \
        "unknown method, only accepts 'fifo', 'lifo'"
    asset_prc = {}
    asset_qty = {}
    for k, v in schema.items():
        asset_prc[k] = {i: j[0] for i, j in v.items()}
        asset_qty[k] = {i: j[1] for i, j in v.items()}

    asset_prc = pd.DataFrame.from_dict(asset_prc).T.fillna(0)
    asset_qty = pd.DataFrame.from_dict(asset_qty).T.fillna(0).to_numpy()

    # cost per unit for current holdings
    if method == 'fifo':
        total = (np.apply_along_axis(fifo, 0, asset_qty) * asset_prc.to_numpy()).sum(axis=0)
    elif method == 'lifo':
        total = (np.apply_along_axis(lifo, 0, asset_qty) * asset_prc.to_numpy()).sum(axis=0)
    total /= asset_qty.sum(axis=0)

    return pd.Series(data=total, index=asset_prc.columns)


def lifo(orderlist: list, snapshot=False) -> list:
    assert len(np.array(orderlist).shape) == 1, \
        "multi-dimensional arrays are not supported, try numpy.apply_along_axis()"

    try:
        first_nonzero = next(x for x, y in enumerate(orderlist) if y)
    except StopIteration:  # if all zeros, return
        return orderlist
    far = deque(orderlist[: first_nonzero])  # all zeros
    near = deque([orderlist[first_nonzero]])

    if snapshot:
        res = []
        if len(far) != 0:
            for i in range(1, len(far)+1):
                res.append([0] * i)
        res.append(list(far + near))

    for i in orderlist[first_nonzero + 1:]:
        sign = np.sign(i)
        # move all leftmost 0s in near to far
        while near:
            if near[0] == 0:
                near.popleft()
                far.append(0)
            else:
                break

        if not near:
            near.append(i)
        elif sign == 0:
            near.append(i)
        elif np.sign(near[0]) == sign:
            near.append(i)
        else:
            tmp = deque()  # for storing right-most zeros
            near_right = near.pop()

            if sign == -1:
                if near_right + i >= 0:
                    near_right += i
                    near.append(near_right)
                    near.append(0)
                    if snapshot:
                        res.append(list(far + near))
                    continue

                while near_right + i < 0:
                    i += near_right
                    tmp.append(0)
                    try:
                        near_right = near.pop()
                    except IndexError:
                        near_right = None
                        tmp.append(i)
                        near += tmp
                        break
                if near_right is not None:
                    near_right += i
                    tmp.append(0)
                    near.append(near_right)
                    near += tmp

            else:
                if near_right + i <= 0:
                    near_right += i
                    near.append(near_right)
                    near.append(0)
                    if snapshot:
                        res.append(list(far + near))
                    continue

                while near_right + i > 0:
                    i += near_right
                    tmp.append(0)
                    try:
                        near_right = near.pop()
                    except IndexError:
                        near_right = None
                        tmp.append(i)
                        near += tmp
                        break
                if near_right is not None:
                    near_right += i
                    tmp.append(0)
                    near.append(near_right)
                    near += tmp
        if snapshot:
            res.append(list(far + near))

    if snapshot:
        return res
    else:
        return list(far + near)


def fifo(orderlist: list, snapshot=False) -> list:
    assert len(np.array(orderlist).shape) == 1, \
        "multi-dimensional arrays are not supported, try numpy.apply_along_axis()"

    try:
        first_nonzero = next(x for x, y in enumerate(orderlist) if y)
    except StopIteration:  # if all zeros, return
        return orderlist
    far = deque(orderlist[: first_nonzero])
    near = deque([orderlist[first_nonzero]])

    if snapshot:
        res = []
        if len(far) != 0:
            for i in range(1, len(far)+1):
                res.append([0] * i)
        res.append(list(far + near))

    for i in orderlist[first_nonzero + 1:]:
        sign = np.sign(i)
        if sign == 0 or np.sign(near[0]) == sign:
            near.append(i)

        else:
            near_left = near.popleft()

            if sign == -1:
                if near_left + i >= 0:
                    near_left += i
                    near.append(0)
                    if near_left == 0:
                        far.append(0)
                    else:
                        near.appendleft(near_left)
                    if snapshot:
                        res.append(list(far + near))
                    continue

                while near_left + i < 0:
                    i += near_left
                    far.append(0)
                    try:
                        near_left = near.popleft()
                    except IndexError:
                        near_left = None
                        near.append(i)
                        break
                if near_left is not None:
                    near_left += i
                    near.append(0)
                    if near_left == 0:
                        far.append(0)
                    else:
                        near.appendleft(near_left)

            else:
                if near_left + i <= 0:
                    near_left += i
                    near.append(0)
                    if near_left == 0:
                        far.append(0)
                    else:
                        near.appendleft(near_left)
                    if snapshot:
                        res.append(list(far + near))
                    continue

                while near_left + i > 0:
                    i += near_left
                    far.append(0)
                    try:
                        near_left = near.popleft()
                    except IndexError:
                        near_left = None
                        near.append(i)
                        break
                if near_left is not None:
                    near_left += i
                    near.append(0)
                    if near_left == 0:
                        far.append(0)
                    else:
                        near.appendleft(near_left)
        if snapshot:
            res.append(list(far + near))

    if snapshot:
        return res
    else:
        return list(far + near)
