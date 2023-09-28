#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import sys
import json
import filecmp
import strict_hdds
import bbki
import bbki.util

sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_util import PrintLoadAvgThread
from helper_bbki import BbkiWrapper
from helper_bbki import BootDirWriter


runMode = sys.argv[1]
kernelVersionInfo = json.loads(sys.argv[2])
kernelCfgRules = json.loads(sys.argv[3])
resultFile = sys.argv[4]

if runMode in ["normal", "setup"]:
    layout = strict_hdds.get_storage_layout()
else:
    layout = None
bbkiObj = BbkiWrapper(layout, kernelVersionInfo)
bbkiKernelBuilder = bbkiObj.getKernelInstaller()

print("        - Fetching...")
bbkiObj.fetchKernel()
for name in bbkiKernelBuilder.kernel_addons:
    bbkiObj.fetchKernelAddon(name)

print("        - Extracting...")
bbkiKernelBuilder.unpack()

print("        - Patching...")
bbkiKernelBuilder.patch_kernel()

print("        - Generating .config file...")
bbkiKernelBuilder.generate_kernel_config_file()

print("        - Generating source signature file...")
bbkiKernelBuilder.generate_source_signature_file()

# is build needed?
bootEntry = bbkiObj.get_pending_boot_entry()
kernelBuildNeeded = False
if not kernelBuildNeeded:
    if bootEntry is None:
        kernelBuildNeeded = True
if not kernelBuildNeeded:
    if not bootEntry.has_kernel_files():
        kernelBuildNeeded = True
if not kernelBuildNeeded:
    if bootEntry != bbkiKernelBuilder.get_progress().target_boot_entry:
        kernelBuildNeeded = True
if not kernelBuildNeeded:
    if not bbki.util.compare_kernel_config_files(bootEntry.kernel_config_filepath, bbkiKernelBuilder.get_progress().kernel_config_filepath):
        kernelBuildNeeded = True
if not kernelBuildNeeded:
    if not filecmp.cmp(bootEntry.kernel_src_signature_filepath, bbkiKernelBuilder.get_progress().kernel_src_signature_filepath, shallow=False):
        kernelBuildNeeded = True

if kernelBuildNeeded:
    with PrintLoadAvgThread("        - Building and installing..."):
        with BootDirWriter(layout):
            bbkiKernelBuilder.install()
else:
    print("        - Same kernel and initramfs, no need for building and installing...")

if kernelBuildNeeded:
    bbkiKernelBuilder.dispose()

os.makedirs(os.path.dirname(resultFile), exist_ok=True)
with open(resultFile, "w", encoding="iso8859-1") as f:
    f.write("%d\n" % (kernelBuildNeeded))
    f.write("%s\n" % (bbkiKernelBuilder.get_progress().target_boot_entry.postfix))
