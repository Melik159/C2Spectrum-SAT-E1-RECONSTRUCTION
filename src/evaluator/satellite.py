"""Spherical Earth geometry and explicitly hypothetical downlink budget."""
import numpy as np

def budget(lat=48.8566,lon=2.3522,satlon=10.,frequency_ghz=12.,diameter_m=1.2,efficiency=.65,temperature_k=150.,eirp_dbw=48.,loss_db=2.):
    phi,lam,sl=np.deg2rad([lat,lon,satlon]); re=6378.137; rg=42164.
    site=re*np.array([np.cos(phi)*np.cos(lam),np.cos(phi)*np.sin(lam),np.sin(phi)])
    satellite=rg*np.array([np.cos(sl),np.sin(sl),0]); v=satellite-site; distance=np.linalg.norm(v)
    east=np.dot(v,[-np.sin(lam),np.cos(lam),0]); north=np.dot(v,[-np.sin(phi)*np.cos(lam),-np.sin(phi)*np.sin(lam),np.cos(phi)]); up=np.dot(v,site/re)
    fspl=20*np.log10(4*np.pi*distance*1000*frequency_ghz*1e9/299792458)
    gain=10*np.log10(efficiency*(np.pi*diameter_m*frequency_ghz*1e9/299792458)**2)
    gt=gain-10*np.log10(temperature_k); cn0=eirp_dbw-fspl-loss_db+gt+228.6
    return {'site_lat_deg':lat,'site_lon_deg':lon,'sat_lon_deg':satlon,'slant_range_km':float(distance),'azimuth_deg':float(np.rad2deg(np.arctan2(east,north))%360),'elevation_deg':float(np.rad2deg(np.arctan2(up,np.hypot(east,north)))),'frequency_ghz_ASSUMPTION':frequency_ghz,'eirp_dbw_ASSUMPTION':eirp_dbw,'temperature_k_ASSUMPTION':temperature_k,'loss_db_ASSUMPTION':loss_db,'antenna_gain_dbi':float(gain),'gt_db_k':float(gt),'fspl_db':float(fspl),'cn0_db_hz':float(cn0),'cn_2p7mhz_db':float(cn0-10*np.log10(2.7e6)),'esn0_2msym_db':float(cn0-10*np.log10(2e6)),'ebn0_e1_db':float(cn0-10*np.log10(2048000)),'margin_against_8db_esn0_ASSUMPTION':float(cn0-10*np.log10(2e6)-8),'one_way_ground_sat_ground_ms':float(2*distance/299792.458*1000)}
