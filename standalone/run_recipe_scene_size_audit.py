"""Size audit of original scene C only, ephemeral ET_REL no device placement."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from run_recipe_arm_object_audit import inspect,FLAGS

HERE=Path(__file__).resolve().parent
UNITS=("recipe_core","recipe_apply","recipe_compact","recipe_picker","recipe_arm_memory","recipe_scene")
ROOTS=("zqs_init","zqs_fn3","zqs_quick_choices","zqs_quick","zqs_move","zqs_view",
       "zqs_preview_current","zqs_ok","zqs_back","zqs_media_lost","zqs_shooting_allowed")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zig",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    z=a.zig.resolve()
    report={"link":"ET_REL temporary only","hardware":"NOT_RUN","camera_sd_write":False,"placement_qualified":False,"profiles":{}}
    with tempfile.TemporaryDirectory(prefix="zq-scene-size-") as tmp:
        out=Path(tmp)
        probe=out/"probe.c"
        probe.write_text('#include "recipe_scene.h"\nconst unsigned char zq_size_scene[sizeof(zqs_scene)]={0};\nconst unsigned char zq_size_screen[sizeof(zqp_screen)]={0};\n',encoding="ascii")
        for isa in ("arm","thumb"):
            flags=tuple(isa+"-freestanding-eabi" if v=="arm-freestanding-eabi" else v for v in FLAGS if v!="-marm")
            if isa=="arm":flags+=("-marm",)
            flags+=("-DZQP_COMPACT_DIRECT","-DZQ_EXTENDED_FORMAT=1","-fno-unwind-tables","-fno-asynchronous-unwind-tables")
            objs=[]
            for unit in (*UNITS,"probe"):
                obj=out/(isa+"-"+unit+".o")
                source=probe if unit=="probe" else HERE/(unit+".c")
                subprocess.run([str(z),"cc",*flags,"-I",str(HERE),"-c",str(source),"-o",str(obj)],cwd=out,check=True)
                if unit!="probe":objs.append(str(obj))
                else:sizes=inspect(obj)["size_symbols"]
            bundle=out/(isa+"-scene.o")
            subprocess.run([str(z),"ld.lld","-r","-m","armelf","--gc-sections",*[v for root in ROOTS for v in ("-u",root)],"-o",str(bundle),*objs],cwd=out,check=True)
            metrics=inspect(bundle)
            if metrics["undefined"]:raise RuntimeError("unexpected unresolved symbols")
            report["profiles"][isa]={"text":metrics["text"],"alloc_nonexec":metrics["alloc_nonexec"],
                "scene_bytes":sizes["zq_size_scene"],"screen_bytes":sizes["zq_size_screen"],
                "max_static_frame":max(metrics["stack_frames"].values(),default=0),
                "undefined":metrics["undefined"],"section_sha256":metrics["object_sha256"],
                "not_included":["native adapter","live framebuffer","guard/boot","native task stack","mapping/alignment"]}
    report["source_sha256"]={n:hashlib.sha256((HERE/(n+".c")).read_bytes()).hexdigest() for n in UNITS}
    with a.report.open("x",encoding="ascii") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
