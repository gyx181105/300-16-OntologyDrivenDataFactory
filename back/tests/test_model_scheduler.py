import pytest
from infrastructure.model_gateway.scheduler import bounded_map

def test_order():
    assert list(bounded_map(lambda x:x*x,range(20),workers=2,batch_size=4)) == [x*x for x in range(20)]

def test_invalid_limits():
    with pytest.raises(ValueError):
        list(bounded_map(str,range(3),workers=0))
