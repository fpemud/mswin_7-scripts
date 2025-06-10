#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import sys
import json
import bbki
import bbki.util
import strict_hwcfg

sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_util import Util
from fm_util import PrintLoadAvgThread
from helper_bbki import BbkiWrapper


bKernelBuildNeeded = Util.str01ToBool(sys.argv[1])
bootEntrySpec = bbki.BootEntrySpec(json.loads(sys.argv[2]))
bootMode = sys.argv[3] if sys.argv[3] != "" else None
mountPoints = sys.argv[4] if sys.argv[4] != "" else None
resultFile = sys.argv[5]

machine = strict_hwcfg.probe()
bbkiObj = BbkiWrapper(machine, bootModeStr=bootMode, mountPointJson=mountPoints)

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

    # is build needed?
    if not bKernelBuildNeeded:
        oldBootEntry = bbkiObj.getPendingBootEntry()
        if oldBootEntry is None:
            bKernelBuildNeeded = True
    if not bKernelBuildNeeded:
        if not oldBootEntry.has_kernel_files():
            bKernelBuildNeeded = True
    if not bKernelBuildNeeded:
        if oldBootEntry.spec != bbkiKernelBuilder.spec:
            bKernelBuildNeeded = True
    if not bKernelBuildNeeded:
        if not bbki.util.compare_kernel_config_files(oldBootEntry.kernel_config_filepath, bbkiKernelBuilder.get_kernel_config_filepath()):
            bKernelBuildNeeded = True

    if bKernelBuildNeeded:
        with PrintLoadAvgThread("        - Building and installing..."):
            bbkiKernelBuilder.install_kernel()
        bootEntry = bbkiKernelBuilder.get_target_boot_entry()
    else:
        print("        - Same kernel, no need for building and installing...")
        bootEntry = oldBootEntry

os.makedirs(os.path.dirname(resultFile), exist_ok=True)
with open(resultFile, "w", encoding="iso8859-1") as f:
    f.write("%s\n" % (Util.boolToStr01(bKernelBuildNeeded)))
    f.write("%s\n" % (bootEntry.postfix))
