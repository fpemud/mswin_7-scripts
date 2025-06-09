#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import sys
import json
import bbki
import bbki.util
import strict_hdds
import strict_hwcfg

sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_util import PrintLoadAvgThread
from helper_bbki import BbkiWrapper


runMode = sys.argv[1]
bSync = (sys.argv[2] == "1")
bootEntrySpec = bbki.BootEntrySpec(json.loads(sys.argv[3]))
bootMode = sys.argv[4] if sys.argv[4] != "" else None
mountPoints = sys.argv[5] if sys.argv[5] != "" else None
resultFile = sys.argv[6]

machine = strict_hwcfg.probe()
bbkiObj = BbkiWrapper(machine, boot_mode_str=bootMode, mount_points_json=mountPoints)

kernelBuildNeeded = None
bootEntry = None
with bbkiObj.getKernelInstaller(bootEntrySpec) as bbkiKernelBuilder:
    print("        - Fetching...")
    bbkiKernelBuilder.fetch_kernel()
    for name in bbkiKernelBuilder.spec.kernel_addons:
        bbkiKernelBuilder.fetch_kernel_addon(name)

    print("        - Extracting...")
    bbkiKernelBuilder.unpack()

    print("        - Patching...")
    bbkiKernelBuilder.patch_kernel()

    print("        - Generating .config file...")
    bbkiKernelBuilder.generate_kernel_config_file()

    if runMode in ["normal", "setup"]:
        oldBootEntry = bbkiObj.getPendingBootEntry()
    else:
        oldBootEntry = None

    # is build needed?
    kernelBuildNeeded = bSync
    if not kernelBuildNeeded:
        if oldBootEntry is None:
            kernelBuildNeeded = True
    if not kernelBuildNeeded:
        if not oldBootEntry.has_kernel_files():
            kernelBuildNeeded = True
    if not kernelBuildNeeded:
        if oldBootEntry.spec != bbkiKernelBuilder.spec:
            kernelBuildNeeded = True
    if not kernelBuildNeeded:
        if not bbki.util.compare_kernel_config_files(oldBootEntry.kernel_config_filepath, bbkiKernelBuilder.get_kernel_config_filepath()):
            kernelBuildNeeded = True

    if kernelBuildNeeded:
        with PrintLoadAvgThread("        - Building and installing..."):
            with strict_hdds.BootDirWriter(layout):
                bbkiKernelBuilder.install_kernel()
        bootEntry = bbkiKernelBuilder.get_target_boot_entry()
    else:
        print("        - Same kernel, no need for building and installing...")
        bootEntry = oldBootEntry

os.makedirs(os.path.dirname(resultFile), exist_ok=True)
with open(resultFile, "w", encoding="iso8859-1") as f:
    f.write("%d\n" % (kernelBuildNeeded))
    f.write("%s\n" % (bootEntry.postfix))
