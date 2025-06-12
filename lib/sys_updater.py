#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import json
import strict_hdds
import strict_hwcfg
from fm_util import Util
from fm_param import FmConst
from helper_bbki import BbkiWrapper
from helper_bbki import BbkiSpecInEtc
from helper_dyncfg import DynCfgModifier
from helper_remote import BuildServerSelector


class FmSysUpdater:

    def __init__(self, param):
        self.param = param
        self.infoPrinter = self.param.infoPrinter

        self.opSync = os.path.join(FmConst.libexecDir, "op-sync.py")
        self.opFetch = os.path.join(FmConst.libexecDir, "op-fetch.py")
        self.opEmergeWorld = os.path.join(FmConst.libexecDir, "op-emerge-world.py")
        self.opEmerge9999 = os.path.join(FmConst.libexecDir, "op-emerge-9999.py")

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

        # get build server
        if BuildServerSelector.hasBuildServerCfgFile():
            self.infoPrinter.printInfo(">> Selecting build server...")
            buildServer = BuildServerSelector.selectBuildServer()
            print("")
        else:
            buildServer = None

        # sync up and start working
        if buildServer is not None:
            self.infoPrinter.printInfo(">> Synchronizing up...")
            buildServer.syncUp()
            buildServer.startWorking()
            print("")

        # sync data and sync down
        try:
            self._exec(buildServer, self.opSync, str(self.infoPrinter.getIndent()), Util.boolToStr01(bSync), json.dumps(bootEntrySpec.to_dict()))
        finally:
            if buildServer is not None:
                buildServer.syncDownSystem()

        # do fetch and build
        if True:
            resultFile = os.path.join(self.param.tmpDir, "result.txt")

            kernelVersion = None
            with bbkiObj.getKernelInstaller(bootEntrySpec) as kernelInstaller:
                kernelVersion = kernelInstaller.get_kernel_version()

            # install kernel, initramfs and bootloader
            with strict_hdds.BootDirWriter(layout):
                self.infoPrinter.printInfo(">> Installing Linux-%s-%s..." % (bootEntrySpec.arch.value, kernelVersion))
                if True:
                    bKernelBuildNeeded = True
                    if self.param.runMode in ["normal", "setup"]:
                        oldBootEntry = bbkiObj.getPendingBootEntry()
                        if oldBootEntry is not None and oldBootEntry.has_kernel_files() and oldBootEntry.spec != bootEntrySpec:
                            bKernelBuildNeeded = False

                    self._exec(buildServer,
                               os.path.join(FmConst.libexecDir, "op-install-kernel.py"),
                               str(self.infoPrinter.getIndent()),
                               json.dumps(bootEntrySpec.to_dict()),
                               Util.boolToStr01(bKernelBuildNeeded),
                               oldBootEntry.postfix if not bKernelBuildNeeded else "",
                               oldBootEntry.kernel_config_filepath if not bKernelBuildNeeded else "",
                               resultFile)
                    # kernelBuilt, postfix = self._parseKernelBuildResult(self._readResultFile(buildServer, resultFile))
                    print("")

                    if buildServer is not None:
                        buildServer.syncDownKernel()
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

            # emerge @world
            self.infoPrinter.printInfo(">> Updating @world...")
            if buildServer is not None:
                try:
                    buildServer.sshExec(self.opEmergeWorld)
                finally:
                    self.infoPrinter.printInfo(">> Synchronizing down system files...")
                    buildServer.syncDownSystem()
                    print("")
            else:
                Util.cmdExec(self.opEmergeWorld)

            # re-emerge all "-9999" packages
            self.infoPrinter.printInfo(">> Updating all \"-9999\" packages...")
            if buildServer is not None:
                try:
                    buildServer.sshExec(self.opEmerge9999)
                finally:
                    self.infoPrinter.printInfo(">> Synchronizing down system files...")
                    buildServer.syncDownSystem()
                    print("")
            else:
                Util.cmdExec(self.opEmerge9999)

            self.infoPrinter.printInfo(">> Updating all elements...")
            # with elemlib.Library(elemlib.Library.PriviledgeLevel.SYSTEM) as locStor:
            #     for e in locStor.get_cached_elements("*/*/*"):
            #         self.infoPrinter.printInfo("        - %s..." % (e.id))
            #         locStor.cache_element(e)

        # end remote build
        if buildServer is not None:
            buildServer.dispose()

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

    def _exec(self, buildServer, *args, base64=False):
        if buildServer is None:
            Util.cmdExec(*args)
        else:
            buildServer.sshExec(*args, base64=base64)

    def _readResultFile(self, buildServer, resultFile):
        if buildServer is None:
            with open(resultFile, "r", encoding="iso8859-1") as f:
                return f.read()
        else:
            return buildServer.getFile(resultFile).decode("iso8859-1")

    def _execAndSyncDownQuietly(self, buildServer, *args, directory=None):
        if buildServer is None:
            Util.cmdExec(*args)
        else:
            buildServer.sshExec(*args)
            buildServer.syncDownDirectory(directory, quiet=True)

    def _parseKernelBuildResult(self, result):
        lines = result.split("\n")
        lines = [x.rstrip() for x in lines if x.rstrip() != ""]
        assert len(lines) == 2
        return (lines[0] != "0", lines[1])       # (kernelBuilt, postfix)
