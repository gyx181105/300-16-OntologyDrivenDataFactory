"""排名转换为保守启发式支持度，不能解释为正确概率。"""
import math

def rank_support(rank: int) -> float:
    if type(rank) is not int or rank < 1:
        raise ValueError("Invalid rank")
    return .8 / math.sqrt(rank)
