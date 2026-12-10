"""Puts the firmware's version in the build, for the VERSION command.

FIRMWARE_VERSION is `git describe` of the repo (a commit hash, with -dirty
when there are uncommitted changes) and FIRMWARE_BUILT the build time. Only
the project's own sources get them (projenv), so a new build time recompiles
main.cpp and not the framework. The same text goes to
<build dir>/firmware_version.txt, which tools/ota.py compares with what the
board answers after an update.
"""

import datetime
import os
import subprocess

Import("env", "projenv")  # noqa: F821 (SCons)


def describe():
    try:
        out = subprocess.run(["git", "describe", "--always", "--dirty", "--abbrev=7"],
                             cwd=env.subst("$PROJECT_DIR"), capture_output=True, text=True, check=True)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


version = describe()
built = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

projenv.Append(CPPDEFINES=[  # noqa: F821
    ("FIRMWARE_VERSION", env.StringifyMacro(version)),
    ("FIRMWARE_BUILT", env.StringifyMacro(built)),
])

build_dir = env.subst("$BUILD_DIR")
os.makedirs(build_dir, exist_ok=True)
with open(os.path.join(build_dir, "firmware_version.txt"), "w", encoding="utf-8") as f:
    f.write(f"FW={version} BUILT={built}\n")
