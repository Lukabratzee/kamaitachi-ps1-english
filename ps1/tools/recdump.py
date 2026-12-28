"""recdump.py PART REC: original and built bytes of a record, text decoded"""
import sys,struct,re
sys.path.insert(0,'tools')
import sce
from ike import Ike
from discio import Disc
p,r=map(int,sys.argv[1:3])
pac=open('extract/SCE.PAC','rb').read()
P={t[0]:t[-1] for t in sce.part_data(pac,Ike("extract/SLPS_017.94"))}
a=sce.records(P[p])[r]
d=Disc('build/kmt_en.bin'); root=d.read(struct.unpack_from('<I',d.read(16,0,2048),158)[0],0,2048)
lba=struct.unpack_from('<I',root,root.index(b'SCE.PAC')-31)[0]
idx=d.read(lba,0,2048); e=[struct.unpack_from('<HH',idx,i) for i in range(0,2048,4)]; k=[x[0] for x in e].index(p)
new=b''.join(d.read(lba+s,0,2048) for s in range(e[k][1],e[k+1][1])); b=sce.records(new)[r]
print('ORIG',re.sub(rb'[\x00-\x1f]',lambda m:b'<%02x>'%m[0][0],a[:1500]).decode('cp932','replace'))
print('NEW',b[:1500])
