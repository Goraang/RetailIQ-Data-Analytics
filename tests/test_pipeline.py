import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pipeline import load,clean,analytics
raw=load(Path(__file__).with_name('fixture.csv')); d,a=clean(raw); k,m,r,h,p,c=analytics(d)
assert a['raw_rows']==9 and a['exact_duplicates_removed']==1 and a['retained_rows']==7
assert k['gross_sales']==90 and k['cancellation_value']==10 and k['net_recorded_sales']==80
assert k['orders']==5 and k['customers']==3
assert h.loc['2010-12',1]==0.5 and h.loc['2010-12',2]==0
assert abs(m.gross_sales.sum()-k['gross_sales'])<0.01
print('All fixture checks passed.')
