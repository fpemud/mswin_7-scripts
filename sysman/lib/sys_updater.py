#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import json
import elemlib
import strict_hdds
import strict_hwcfg
from fm_util import Util
from fm_param import FmConst
from helper_bbki import BbkiWrapper
from helper_bbki import BbkiSpecInEtc
from helper_dyncfg import DynCfgModifier
from helper_remote import RemoteOrLocalBuild


class FmSysUpdater:

    def __init__(self, param):
        self.param = param
        self.infoPrinter = self.param.infoPrinter

    def update(self, bSync):
        self.infoPrinter.printInfo(">> Preparing...")
        machine = None
        layout = None
        bootEntrySpec = None
        if True:
            self.param.sysChecker.init(False, False)
            self.param.sysChecker.basicCheck()

            DynCfgModifier.update()

            machine = strict_hwcfg.probe()

            if self.param.runMode in ["normal", "setup"]:
                layout = strict_hdds.get_storage_layout()

            bbkiObj = BbkiWrapper(machine, layout=layout)

            bootEntrySpec = None
            if not bSync:
                if self.param.runMode in ["normal", "setup"]:
                    be = bbkiObj.getPendingBootEntry()
                    if be is not None:
                        bootEntrySpec = be.spec
            if bootEntrySpec is None:
                bootEntrySpec = BbkiSpecInEtc().get_spec()

            # set system to unstable status
            if self.param.runMode in ["normal", "setup"]:
                if bbkiObj.isStable():
                    with strict_hdds.BootDirWriter(layout):
                        bbkiObj.setStable(False)

            print("")

        with RemoteOrLocalBuild(self.infoPrinter) as obj:
            # sync
            with obj.getExecContent(syncDownType="system") as ctx:
                ctx.exec(os.path.join(FmConst.libexecDir, "op-sync.py"),
                         str(self.infoPrinter.getIndent()),
                         Util.boolToStr01(bSync),
                         json.dumps(bootEntrySpec.to_dict()))

            # fetch and build
            if True:
                kernelVersion = None
                with bbkiObj.getKernelInstaller(bootEntrySpec) as kernelInstaller:
                    kernelVersion = kernelInstaller.get_kernel_version()

                # install kernel, initramfs and bootloader
                with strict_hdds.BootDirWriter(layout):
                    self.infoPrinter.printInfo(">> Installing Linux-%s-%s..." % (bootEntrySpec.arch.value, kernelVersion))
                    with obj.getExecContent(syncDownType="kernel") as ctx:
                        bKernelBuildNeeded = True
                        if not bSync and self.param.runMode in ["normal", "setup"]:
                            oldBootEntry = bbkiObj.getPendingBootEntry()
                            if oldBootEntry is not None and oldBootEntry.has_kernel_files() and oldBootEntry.spec != bootEntrySpec:
                                bKernelBuildNeeded = False

                        resultFile = os.path.join(self.param.tmpDir, "result.txt")
                        ctx.exec(os.path.join(FmConst.libexecDir, "op-install-kernel.py"),
                                 str(self.infoPrinter.getIndent()),
                                 json.dumps(bootEntrySpec.to_dict()),
                                 Util.boolToStr01(bKernelBuildNeeded),
                                 oldBootEntry.postfix if not bKernelBuildNeeded else "",
                                 oldBootEntry.kernel_config_filepath if not bKernelBuildNeeded else "",
                                 resultFile)
                        print("")

                    self.infoPrinter.printInfo(">> Creating initramfs...")
                    if True:
                        if self.param.runMode in ["normal", "setup"]:
                            bbkiObj.updateInitramfs()
                        else:
                            print("WARNING: Running in \"%s\" mode, do NOT create initramfs!!!" % (self.param.runMode))
                        print("")

                    self.infoPrinter.printInfo(">> Updating boot-loader...")
                    if self.param.runMode in ["normal", "setup"]:
                        bbkiObj.updateBootloader()
                    else:
                        print("WARNING: Running in \"%s\" mode, do NOT maniplate boot-loader!!!" % (self.param.runMode))
                    print("")

                # synchronize boot partitions
                if layout is not None and layout.name in ["efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]:
                    dstList = layout.get_pending_esp_list()
                    if len(dstList) > 0:
                        with self.infoPrinter.printInfoAndIndent(">> Synchronizing boot partitions..."):
                            for dst in dstList:
                                self.infoPrinter.printInfo("        - %s to %s..." % (layout.get_esp(), dst))
                                layout.sync_esp(dst)
                        print("")

            with obj.getExecContent(syncDownType="system") as ctx:
                # emerge @world
                self.infoPrinter.printInfo(">> Updating @world...")
                ctx.exec(os.path.join(FmConst.libexecDir, "op-emerge-world.py"))

                # re-emerge all "-9999" packages
                self.infoPrinter.printInfo(">> Updating all \"-9999\" packages...")
                ctx.exec(os.path.join(FmConst.libexecDir, "op-emerge-9999.py"))

        with self.infoPrinter.printInfoAndIndent(">> Updating elements..."):
            with elemlib.Library(system_library_or_user_library=True) as sysLib:
                with self.infoPrinter.printInfoAndIndent("- Synchronize metadata..."):
                    for etype in FmConst.supportElementTypes:
                        self.infoPrinter.printInfo("- Type %s..." % (etype))
                        sysLib.sync(etype)
                with self.infoPrinter.printInfoAndIndent("- Update cached elements..."):
                    for etype in FmConst.supportElementTypes:
                        for elem in sysLib.get_elements(etype, "*", "*"):
                            self.infoPrinter.printInfo("- Type: %s, Source: %s, Index: %s..." % (elem.etype, elem.esource, elem.eindex))
                            cachedPartNameList = [x.pname for x in elem.get_parts() if x.get_local_path() is not None]
                            elem.cache(cachedPartNameList)

    def stablize(self):
        machine = strict_hwcfg.probe()
        layout = strict_hdds.get_storage_layout()
        bbkiObj = BbkiWrapper(machine, layout=layout)

        self.infoPrinter.printInfo(">> Stablizing...")
        with strict_hdds.BootDirWriter(layout):
            bbkiObj.setStable(True)
        print("")

        if layout.name in ["efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]:
            dstList = layout.get_pending_esp_list()
            if len(dstList) > 0:
                with self.infoPrinter.printInfoAndIndent(">> Synchronizing boot partitions..."):
                    for dst in dstList:
                        self.infoPrinter.printInfo("        - %s to %s..." % (layout.get_esp(), dst))
                        layout.sync_esp(dst)
                print("")

    def updateAfterHddAddOrRemove(self, layout, bbkiObj):
        pendingBe = bbkiObj.getPendingBootEntry()
        if pendingBe is None:
            raise Exception("No boot entry found!")

        # re-create initramfs
        with strict_hdds.BootDirWriter(layout):
            self.infoPrinter.printInfo(">> Recreating initramfs...")
            bbkiObj.updateInitramfs()
            print("")

            self.infoPrinter.printInfo(">> Updating boot-loader...")
            bbkiObj.updateBootloader()
            print("")

        # synchronize boot partitions
        if layout.name in ["efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]:
            dstList = layout.get_pending_esp_list()
            if len(dstList) > 0:
                with self.infoPrinter.printInfoAndIndent(">> Synchronizing boot partitions..."):
                    for dst in dstList:
                        self.infoPrinter.printInfo("        - %s to %s..." % (layout.get_esp(), dst))
                        layout.sync_esp(dst)
                print("")

    def _parseKernelBuildResult(self, result):
        lines = result.split("\n")
        lines = [x.rstrip() for x in lines if x.rstrip() != ""]
        assert len(lines) == 2
        return (lines[0] != "0", lines[1])       # (kernelBuilt, postfix)
