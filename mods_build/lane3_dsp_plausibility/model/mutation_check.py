"""
mutation_check.py -- proves the verification harness has teeth.

Each mutant MUST make run_tests.py FAIL. Mutants are built in a temporary
directory; the deliverable sources/binaries are never touched.
  C1  tpf_core.h  TPF_N_PERMISSIVE 3 -> 2          (rule change, host + DSP)
  C2  tpf_core.h  R1 compare '>' -> '>='            (boundary)
  C3  tpf_core.h  compaction keeps order reversed   (output layout)
  S1  c64sim      load latency 4 -> 5               (simulator semantics)
  S2  c64sim      branch delay 5 -> 4               (simulator semantics)
  P1  tpf_model   GAP_MAX 3 -> 4                    (reference model)
Usage: python -B mutation_check.py [--log ../logs/mutation_report.txt]
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE.parent
TI = pathlib.Path(r"D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12")
CL6X_FLAGS = ["-mv6400+", "--abi=eabi", "--mem_model:data=far", "--mem_model:const=far", "--no_compress",
              "--disable_software_pipeline", "-O2"]


def build_variant(tmp: pathlib.Path, header_patch) -> None:
    src = tmp / "src"
    src.mkdir()
    for f in ("tpf_core.h", "tpf_dsp.c", "tpf_dsp.cmd"):
        shutil.copy(LANE / "src" / f, src / f)
    h = (src / "tpf_core.h").read_text(encoding="utf-8")
    old, new = header_patch
    assert h.count(old) == 1, old
    (src / "tpf_core.h").write_text(h.replace(old, new), encoding="utf-8")
    b = tmp / "build"
    b.mkdir()
    subprocess.run([str(TI / "bin" / "cl6x"), *CL6X_FLAGS, f"--include_path={TI / 'include'}",
                    f"--include_path={src}", f"--obj_directory={b}", str(src / "tpf_dsp.c"), "-z",
                    str(src / "tpf_dsp.cmd"), "-o", str(b / "tpf_dsp.out")], check=True, capture_output=True)
    dis = subprocess.run([str(TI / "bin" / "dis6x"), str(b / "tpf_dsp.out")], check=True, capture_output=True,
                         text=True).stdout
    (b / "tpf_dsp.dis").write_text(dis, encoding="utf-8")
    shim = (LANE / "host" / "tpf_host_shim.c").read_text(encoding="utf-8").replace(
        '"../src/tpf_core.h"', f'"{(src / "tpf_core.h").as_posix()}"')
    (tmp / "shim.c").write_text(shim, encoding="utf-8")
    subprocess.run(["gcc", "-O2", "-std=c99", "-shared", "-o", str(tmp / "host.dll"), str(tmp / "shim.c")],
                   check=True, capture_output=True)


def run_suite(env_extra: dict, model_dir: pathlib.Path = HERE) -> int:
    env = dict(os.environ, **env_extra)
    r = subprocess.run([sys.executable, "-B", str(model_dir / "run_tests.py"), "--fuzz-frames", "400",
                        "--log", os.devnull, "--vectors", os.devnull],
                       env=env, capture_output=True, text=True)
    return r.returncode


def patched_model_dir(tmp: pathlib.Path, fname: str, old: str, new: str) -> pathlib.Path:
    d = tmp / "model"
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns("__pycache__"))
    t = (d / fname).read_text(encoding="utf-8")
    assert t.count(old) == 1, old
    (d / fname).write_text(t.replace(old, new), encoding="utf-8")
    return d


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=str(LANE / "logs" / "mutation_report.txt"))
    a = ap.parse_args()
    lines = []
    ok_all = True
    base = run_suite({})
    lines.append(f"baseline (no mutation): {'PASS' if base == 0 else 'FAIL'} (must PASS)")
    ok_all &= base == 0
    c_mut = {
        "C1 N_PERMISSIVE 3->2": ("#define TPF_N_PERMISSIVE  3u", "#define TPF_N_PERMISSIVE  2u"),
        "C2 R1 '>' -> '>='": ("v_bits > tpf_r1_thr_bits", "v_bits >= tpf_r1_thr_bits"),
        "C3 compaction order": ("            if (j != i) {", "            if (j != i && 0) {"),
    }
    for name, patch in c_mut.items():
        with tempfile.TemporaryDirectory() as t:
            tmp = pathlib.Path(t)
            build_variant(tmp, patch)
            rc = run_suite({"TPF_BUILD_DIR": str(tmp / "build"), "TPF_HOST_DLL": str(tmp / "host.dll")})
            lines.append(f"{name}: suite {'FAILED (detected)' if rc else 'PASSED (NOT detected!)'}")
            ok_all &= rc != 0
    py_mut = {
        "S1 sim load latency 4->5": ("c64sim.py", '"LDW": 4, "LDNDW": 4, "LDDW": 4', '"LDW": 5, "LDNDW": 5, "LDDW": 5'),
        "S2 sim branch delay 5->4": ("c64sim.py", "self.branches.append((self.cycle + 5, target))",
                                     "self.branches.append((self.cycle + 4, target))"),
        "P1 model GAP_MAX 3->4": ("tpf_model.py", "GAP_MAX = 3", "GAP_MAX = 4"),
    }
    for name, (f, old, new) in py_mut.items():
        with tempfile.TemporaryDirectory() as t:
            d = patched_model_dir(pathlib.Path(t), f, old, new)
            rc = run_suite({"TPF_BUILD_DIR": str(LANE / "build"),
                            "TPF_HOST_DLL": str(LANE / "host" / "tpf_host.dll")}, d)
            lines.append(f"{name}: suite {'FAILED (detected)' if rc else 'PASSED (NOT detected!)'}")
            ok_all &= rc != 0
    lines.append(f"OVERALL: {'PASS' if ok_all else 'FAIL'} (every mutant detected, baseline clean)")
    print("\n".join(lines))
    pathlib.Path(a.log).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
