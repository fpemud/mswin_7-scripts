#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import json
import strict_hdds
import strict_hwcfg
from fm_util import Util
from fm_param import FmConst
from helper_bbki import BbkiWrapper
from helper_dyncfg import DynCfgModifier
from helper_remote import BuildServerSelector


class FmSysCleaner:

    def __init__(self, param):
        self.param = param
        self.infoPrinter = self.param.infoPrinter

        self.opCleanPkgAndUse = os.path.join(FmConst.libexecDir, "op-clean-packages-useflags.py")

    def clean(self, bPretend):
        self.infoPrinter.printInfo(">> Preparing...")
        if True:
            self.param.sysChecker.init(False, False)
            self.param.sysChecker.basicCheck(repositoryOverlayCheck=True)
            DynCfgModifier.update()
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

        # clean old kernel files
        self.infoPrinter.printInfo(">> Removing old kernel files...")
        if True:
            machine = strict_hwcfg.probe()
            if self.param.runMode in ["normal", "setup"]:
                layout = strict_hdds.get_storage_layout()
            else:
                layout = None
            bbkiObj = BbkiWrapper(machine, layout=layout)
            resultFile = os.path.join(self.param.tmpDir, "result.txt")
            bFileRemoved = False

            with strict_hdds.BootDirWriter(layout):
                self._exec(buildServer,
                           os.path.join(FmConst.libexecDir, "op-clean-kernel.py"),
                           bbkiObj.cfg.get_boot_mode().value if layout is not None else "",
                           json.dumps(bbkiObj.cfg.get_mount_points()) if layout is not None else "",
                           Util.boolToStr01(bPretend),
                           resultFile)
                bFileRemoved = self._parseKernelCleanResult(self._getFile(buildServer, resultFile, "iso8859-1"))
                print("")

                if bFileRemoved:
                    if buildServer is not None:
                        self.infoPrinter.printInfo(">> Synchronizing down /boot, /lib/modules and /lib/firmware...")
                        buildServer.syncDownKernel()
                        print("")

                    self.infoPrinter.printInfo(">> Updating boot-loader...")
                    if self.param.runMode in ["normal", "setup"]:
                        bbkiObj.updateBootloaderAfterCleaning()
                    else:
                        print("WARNING: Running in \"%s\" mode, do NOT maniplate boot-loader!!!" % (self.param.runMode))
                    print("")

            if layout is not None and layout.name in ["efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]:
                dstList = layout.get_pending_esp_list()
                if bFileRemoved and len(dstList) > 0:
                    with self.infoPrinter.printInfoAndIndent(">> Synchronizing boot partitions..."):
                        for dst in dstList:
                            self.infoPrinter.printInfo("        - %s to %s..." % (layout.get_esp(), dst))
                            layout.sync_esp(dst)
                    print("")

        # clean not-used packages and USE flags
        self.infoPrinter.printInfo(">> Cleaning packages...")
        self._exec(buildServer, self.opCleanPkgAndUse, "%d" % (bPretend))
        print("")

        # sync down system files
        if not bPretend and buildServer is not None:
            self.infoPrinter.printInfo(">> Synchronizing down system files...")
            buildServer.syncDownSystem()
            print("")

        # clean distfiles
        # sync down distfiles directory quietly since there's only deletion
        self.infoPrinter.printInfo(">> Cleaning %s..." % (FmConst.distDir))
        self._execAndSyncDownQuietly(buildServer, "eclean-dist", directory=FmConst.distDir)
        print("")

        # end remote build
        if buildServer is not None:
            buildServer.dispose()

    def _exec(self, buildServer, *args):
        if buildServer is None:
            Util.cmdExec(*args)
        else:
            buildServer.sshExec(*args)

    def _execAndSyncDownQuietly(self, buildServer, *args, directory=None):
        if buildServer is None:
            Util.cmdExec(*args)
        else:
            buildServer.sshExec(*args)
            buildServer.syncDownDirectory(directory, quiet=True)

    def _getFile(buildServer, resultFile, encoding):
        if buildServer is None:
            with open(resultFile, "r", encoding=encoding) as f:
                return f.read()
        else:
            return buildServer.getFile(resultFile).decode(encoding)

    def _parseKernelCleanResult(self, result):
        lines = result.split("\n")
        lines = [x.rstrip() for x in lines if x.rstrip() != ""]
        assert len(lines) == 1
        return (lines[0] != "0")
