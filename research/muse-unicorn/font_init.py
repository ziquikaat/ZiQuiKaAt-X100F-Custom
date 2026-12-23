from unicorn import *
from unicorn.arm_const import *
import json
img=open('/home/hatch/workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin','rb').read()
dat=open('/home/hatch/workspace/private-inputs/fujios-fj086/X100F-FIXED-ACROS-OVERLAY-TRIAL/FPUPDATE.DAT','rb').read()
uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
for base,size in [(0,0x3000000),(0x31fe000,0x100000),(0x30000000,0x10000)]:
 uc.mem_map(base,size)
uc.mem_write(0,img[:0x3000000])
uc.mem_write(0x790000,bytes(b^0xff for b in dat[0x273025c:0x277025c]))
uc.mem_write(0x1081a48,bytes([5]))
uc.reg_write(UC_ARM_REG_SP,0x3000f000)
# VFP init
uc.emu_start(0x58ccc,0x58cec,count=20);uc.reg_write(UC_ARM_REG_SP,0x3000f000);uc.emu_start(0x59228,0x59230,count=10)
uc.reg_write(UC_ARM_REG_R0,5);uc.reg_write(UC_ARM_REG_SP,0x3000f000);uc.reg_write(UC_ARM_REG_LR,0x40000000)
try:
 uc.emu_start(0x25dbb9c,0x40000000,count=5000000)
 print('pc',hex(uc.reg_read(UC_ARM_REG_PC)),'r0',uc.reg_read(UC_ARM_REG_R0),'handle',hex(int.from_bytes(uc.mem_read(0x20bacc4,4),'little')))
except Exception as e:
 print('fail',e,'pc',hex(uc.reg_read(UC_ARM_REG_PC)),'r0-r3',[uc.reg_read(UC_ARM_REG_R0+i) for i in range(4)])
