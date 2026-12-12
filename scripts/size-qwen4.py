#!/usr/bin/env python3
"""Estimate the Q4 graph using verified GGUF directories, never weight data.

Linux only. Run from the repository root. Link a temporary diagnostic against
the existing Vulkan build. See docs/phase-2a.md for interpretation.
"""
import contextlib
import fcntl
import os
from pathlib import Path
import resource
import runpy
import subprocess
import tempfile

root = Path(os.environ.get("AI_ROOT", Path.home() / "ai"))
src = root / "engines/llama.cpp"
lib = root / "engines/build-vulkan-441c2309d1ba/bin"
cache = root / "cache/braci"
pin = "441c2309d1ba6f28b2d493b23e308e68211c081c"
if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src, text=True).strip() != pin:
    raise RuntimeError("Unexpected llama.cpp revision")
gguf = runpy.run_path("scripts/inspect-qwen4.py")
with contextlib.ExitStack() as stack:
    work = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=cache)))
    exe = work / "size"
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "scripts/qwen4-size.cpp",
                    "-I", src / "include", "-I", src / "ggml/include", "-I", src / "src",
                    "-L", lib, f"-Wl,-rpath,{lib}", "-lllama", "-lggml", "-lggml-base", "-o", exe], check=True)
    descriptors = []
    for part, (size, length, _) in enumerate(gguf["PARTS"], 1):
        prefix = gguf["fetch"](part)
        fd = os.memfd_create("directory-only", os.MFD_ALLOW_SEALING)
        stack.callback(os.close, fd)
        if os.write(fd, prefix) != length:
            raise OSError("Short directory write")
        # Only the logical length covers tensor offsets. All payload is absent.
        os.ftruncate(fd, size)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW |
                    fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
        descriptors.append(fd)

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    env = dict(os.environ, MESA_SHADER_CACHE_DISABLE="true")
    result = subprocess.run([exe, *(f"/proc/self/fd/{fd}" for fd in descriptors)],
                            pass_fds=descriptors, env=env, stdout=subprocess.PIPE,
                            text=True, check=True, timeout=120)
    print("ngl,no_host,repack,buffer,model_bytes,context_bytes,compute_bytes")
    print(result.stdout, end="")
