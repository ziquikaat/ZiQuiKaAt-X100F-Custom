"""Local stock CPU trace entrypoint; no device access or firmware export."""
import argparse,json,sys,time
from pathlib import Path
from tools import x100f_menu_dispatch_audit as dispatch
from tools import x100f_menu_mode3_audit as mode3
from tools import x100f_film_policy_audit as base
ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT.parent/(ROOT.name+"-private")
ANALYSIS=PRIVATE/"re-analysis-x100f-212-20261217"
DEPS=ROOT.parent/(ROOT.name+"-scratch")/"toolchains"/"arm-emulation-20261217"/"site"
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--grid",action="store_true",help="replay full 88-case grid")
    args=p.parse_args()
    dat=PRIVATE/"official-x100f-2.12-20261217"/"FPUPDATE.DAT"
    catalog=ROOT/"upstream/fujimod/catalog/firmware/x100f/2.12/ui-setting-names.generated.json"
    base.require(base.digest(dat)==base.DAT_SHA and base.digest(catalog)==base.CAT_SHA,"exact local stock inputs")
    image=(ANALYSIS/"analysis-only-stock-ram.bin").read_bytes()
    mm=base.memory_map(image,json.loads((ANALYSIS/"x100f-212.recipe.json").read_text()),json.loads((ANALYSIS/"sd-preload-locator.json").read_text()))
    base.require(base.SECTION5 in mm["initialized_intervals"],"section identity")
    base.static_check(image)
    sys.path.insert(0,str(DEPS.resolve()))
    import unicorn,capstone
    from unicorn import arm_const
    for backend in (unicorn,capstone):
        base.require(Path(backend.__file__).resolve().is_relative_to(DEPS.resolve()),"local emulator dependencies")
    t=time.monotonic()
    if args.grid:
        result=dispatch.run(image,unicorn,arm_const,capstone,True)
        printable={k:v for k,v in result.items() if k!="cases"}
    else:
        dispatch.static_check(image,capstone);mode3.static_check(image,capstone)
        mode3.dispatch.static_check(image,capstone);mode3.owner.static_check(image,capstone)
        mode3.post.callbacks.static_check(image,capstone);mode3.post.locks.static_return_check(image,capstone)
        footprint,_=base.static_footprint(image,capstone);packets=[]
        def observe(event,index,assignment,key,data):
            if index==2 and assignment==9 and key==13:base.require(event==4,"Fn3 event");packets.append(data)
        mode3.vis.emit(image,unicorn,arm_const,on_request=observe)
        base.require(len(packets)==1,"Fn3 mailbox")
        c=mode3.NativeSnapshotConsumer(image,unicorn,arm_const);c.prepare(packets[0]);c.saved_sp=c.m.reg_read(arm_const.UC_ARM_REG_SP)
        base.require(c.snap_returned and c.copy_count==1,"native initial snapshot")
        a=dispatch.SnapshotArena(image,unicorn,arm_const,footprint)
        native=a.run_mode3(c,(29,4,0,5),(29,44,mode3.owner.GUARDS[0]))
        base.require(native["boundary"]=="root_wrapper_return","native menu opened")
        publication=a.publish(image);caller=a.run_caller()
        printable=dict(model="X100F",version="2.12",scope="one synthetic stock event; actual ARM instructions",stock_firmware_booted=False,renderer_executed=False,hardware=False,boot_authorized=False,mode3_route=native,record_publication=publication,caller_snapshot=caller)
    printable["seconds"]=round(time.monotonic()-t,3)
    print(json.dumps(printable,indent=2))
    return 0
if __name__=="__main__":sys.exit(main())
