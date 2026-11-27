"""Explicit numerical definitions for publication views."""
import numpy as np

def fold(bits,period,rows=None,offset=0):
    bits=np.asarray(bits)
    if bits.ndim!=1 or period<1 or offset<0:raise ValueError('Invalid raster dimensions')
    available=max(0,(len(bits)-offset)//period)
    rows=available if rows is None else min(rows,available)
    return bits[offset:offset+rows*period].reshape(rows,period)

def entropy(matrix):
    matrix=np.asarray(matrix)
    if matrix.ndim!=2 or len(matrix)==0:raise ValueError('Empty or non-matrix input')
    p=matrix.mean(axis=0);h=np.zeros_like(p,dtype=float);mask=(p>0)&(p<1)
    h[mask]=-p[mask]*np.log2(p[mask])-(1-p[mask])*np.log2(1-p[mask])
    return h

def slot_activity(frames,window=80):
    """Fraction of adjacent octets changing, over 10 ms windows at 8 kframe/s.

    This is a descriptive activity statistic, not a semantic classifier.
    """
    frames=np.asarray(frames)
    if frames.ndim!=2 or frames.shape[1]!=32 or window<2:raise ValueError('E1 shape or window')
    n=len(frames)//window
    blocks=frames[:n*window].reshape(n,window,32)
    return np.mean(blocks[:,1:]!=blocks[:,:-1],axis=1).T
