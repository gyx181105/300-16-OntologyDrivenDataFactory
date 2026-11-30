"""有界任务调度，保持输入顺序；不绕过网关授权或请求预算。"""
from concurrent.futures import ThreadPoolExecutor
from itertools import islice

def bounded_map(call, items, *, workers=4, batch_size=16):
    if not 1 <= workers <= 16 or not workers <= batch_size <= 128:
        raise ValueError("Invalid scheduling limits")
    iterator = iter(items)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while batch := list(islice(iterator, batch_size)):
            yield from pool.map(call, batch)
