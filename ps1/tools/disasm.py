"""disasm.py FROM-TO... : the game's code (hex addresses without the leading 800), with resolved addresses and strings."""
import os, sys
from capstone import *
exe=open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'extract', 'SLPS_017.94'),'rb').read(); off=lambda a:a-0x80010000+0x800
md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN); md.skipdata=True
for r in sys.argv[1:]:
    a,b=(int(x,16)|0x80000000 for x in r.split('-')); print('---',r)
    hi={}
    for i in md.disasm(exe[off(a):off(b)],a):
        o=i.op_str; n=''
        p=o.replace('$','').split(', ')
        if i.mnemonic=='lui': hi[p[0]]=int(p[1],16)<<16
        elif i.mnemonic in('addiu','ori') and p[1] in hi:
            v=(hi[p[1]]+int(p[2],0))&0xffffffff; n=hex(v); 
        elif '(' in o:
            x,r2=p[-1].rstrip(')').split('(') if '(' in p[-1] else ('0','')
            if r2 in hi: n=hex((hi[r2]+int(x or '0',0))&0xffffffff)
        if n and 0x80010000<=int(n,16)<0x80012500:
            s=exe[off(int(n,16)):].split(b'\0')[0]
            try: n+=' '+s.decode('cp932')[:20]
            except Exception: pass
        if i.mnemonic=='nop': continue
        print(hex(i.address)[4:],i.mnemonic,o.replace('$',''),(';'+n) if n else '')
