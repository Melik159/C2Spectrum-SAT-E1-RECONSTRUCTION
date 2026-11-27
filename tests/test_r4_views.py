import importlib.util
from pathlib import Path
import numpy as np
import pytest

p=Path(__file__).resolve().parents[1]/'tools/r4/views.py'
spec=importlib.util.spec_from_file_location('r4views',p);v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)

def test_raster_phase_and_tail_are_explicit():
    x=np.array([1,0,0,1,0,0,1,0,0,1])
    assert v.fold(x,3).tolist()==[[1,0,0]]*3
    assert v.fold(x,3,offset=1).tolist()==[[0,0,1]]*3
    assert v.fold(x,4).tolist()==[[1,0,0,1],[0,0,1,0]]

def test_entropy_constant_and_balanced_columns():
    assert np.allclose(v.entropy([[0,0,1],[0,1,1]]),[0,1,0])

def test_activity_does_not_label_a_service():
    x=np.zeros((8,32),dtype=np.uint8);x[:,16]=np.arange(8)%2
    y=v.slot_activity(x,4)
    assert y.shape==(32,2)
    assert np.all(y[16]==1) and np.count_nonzero(y)==2

def test_invalid_view_shapes_rejected():
    with pytest.raises(ValueError):v.fold([0,1],0)
    with pytest.raises(ValueError):v.entropy(np.empty((0,2)))
    with pytest.raises(ValueError):v.slot_activity(np.zeros((8,31)))
