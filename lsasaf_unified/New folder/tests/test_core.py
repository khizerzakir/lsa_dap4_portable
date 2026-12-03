import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import xarray as xr
import pytest
from access import indices,bbox_check,select
from products import slots,url
from query import batches,transform
from authentication import auth_scope
import netrc
import os

def test_slots():
    assert list(slots('2004-01-16','2004-03-16','day15').day)==[15,15]
    assert len(slots('2004-02-01','2004-02-29','D'))==29

def test_url():
    s={'path':'MSG/MDFAPAR/NETCDF/','prefix':'NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk'}
    assert url(s,pd.Timestamp('2004-02-19')).endswith('/2004/02/19/NETCDF4_LSASAF_MSG_FAPAR_MSG-Disk_200402190000.nc')

def test_select_and_statistics():
    ds=xr.Dataset({'FAPAR':(('time','lat','lon'),np.arange(12.).reshape(1,3,4))},coords={'time':[np.datetime64('2004-02-19')],'lat':[3.,2.,1.],'lon':[0.,1.,2.,3.]})
    sub=select(ds,['FAPAR'],pd.Timestamp('2004-02-19'),(1,1,2,2))
    assert sub.FAPAR.shape==(1,2,2)
    assert transform(sub,'statistics')['maximum'].item()==10
    assert transform(sub,'temporal_mean').FAPAR.shape==(2,2)

def test_batch():
    d=slots('2004-01-01','2004-02-29','D')
    assert [len(x) for x in batches(d,31)]==[31,29]
    with pytest.raises(ValueError): list(batches(d,10,True))

def test_auth(monkeypatch,tmp_path):
    monkeypatch.delenv('NETRC',raising=False); monkeypatch.setenv('LSASAF_USERNAME','test'); monkeypatch.setenv('LSASAF_PASSWORD','a b"c')
    with auth_scope(tmp_path/'absent.env'):
        p=os.environ['NETRC']; assert netrc.netrc(p).authenticators('thredds.lsasvcs.ipma.pt')==('test','','a b"c')
    assert 'NETRC' not in os.environ and not Path(p).exists()
