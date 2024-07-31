#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import gstage4
import wstage4
import strict_hwcfg
from fm_util import FmUtil
from fm_param import FmConst
from stage4_gentoo import Stage4GentooBuilder
from stage4_mswin import Stage4WinXpBuilder
from stage4_mswin import Stage4Win7Builder
from helper_dyncfg import DynCfgModifier
from helper_pkg_warehouse import CloudOverlayDb
from helper_assist_disk import AssistOsBuilder
from helper_assist_disk import AssistDiskBuilder


class FmSwapManager:

    def __init__(self, param):
        self.param = param

    def enableSwap(self, layout):
        if layout.name in ["bios-ext4", "efi-ext4"]:
            if layout.dev_swap is None:
                layout.create_swap_file()
        elif layout.name in ["efi-bcache-btrfs", "efi-bcachefs"]:
            if layout.dev_swap is None:
                raise Exception("no swap partition")
        else:
            assert False

        serviceName = FmUtil.path2SwapServiceName(layout.dev_swap)
        self._createSwapService(layout.dev_swap, serviceName)
        self._enableSwapService(layout.dev_swap, serviceName)

    def disableSwap(self, layout):
        serviceName = FmUtil.path2SwapServiceName(layout.dev_swap)
        self._disableSwapService(layout.dev_swap, serviceName)
        self._removeSwapService(layout.dev_swap, serviceName)

        if layout.name in ["bios-ext4", "efi-ext4"]:
            layout.remove_swap_file()
        elif layout.name in ["efi-bcache-btrfs", "efi-bcachefs"]:
            pass
        else:
            assert False

    def _createSwapService(self, path, serviceName):
        fullf = os.path.join("/etc/systemd/system", serviceName)
        fileContent = self.__genSwapServFile(path)

        if os.path.exists(fullf):
            with open(fullf, "r") as f:
                if f.read() == fileContent:
                    return

        with open(fullf, "w") as f:
            f.write(fileContent)

    def _removeSwapService(self, path, serviceName):
        os.unlink(os.path.join("/etc/systemd/system", serviceName))

    def _enableSwapService(self, path, serviceName):
        FmUtil.cmdCall("systemctl", "enable", serviceName)
        if self.param.runMode == "normal":
            FmUtil.cmdCall("systemctl", "start", serviceName)
        elif self.param.runMode == "setup":
            FmUtil.cmdCall("swapon", path)
        else:
            assert False

    def _disableSwapService(self, path, serviceName):
        if self.param.runMode == "normal":
            FmUtil.cmdCall("systemctl", "stop", serviceName)
        elif self.param.runMode == "setup":
            FmUtil.cmdCall("swapoff", path)
        else:
            assert False
        FmUtil.cmdCall("systemctl", "disable", serviceName)

    def __genSwapServFile(self, swapfile):
        buf = ""
        buf += "[Unit]\n"
        if swapfile.startswith("/dev"):
            buf += "Description=Swap Partition\n"
        else:
            buf += "Description=Swap File\n"
        buf += "\n"
        buf += "[Swap]\n"
        buf += "What=%s\n" % (swapfile)
        buf += "\n"
        buf += "[Install]\n"
        buf += "WantedBy=swap.target\n"
        return buf


class FmLoggingManager:

    def __init__(self, param):
        self.param = param

    def getLogCfg(self):
        pass

    def setLogCfg(self):
        pass


class FmOtherHostManager:

    def __init__(self, param):
        self.param = param
        self.infoPrinter = self.param.infoPrinter

    def buildAssistDisk(self, devPath, bWithStage4, bUseCache):
        # check
        if devPath.endswith(".iso"):
            pass
        elif re.fullmatch("/dev/sd.*", devPath) is not None:
            diskMinSizeInGb = 10 if bWithStage4 else 1
            if not FmUtil.isBlkDevUsbStick(devPath):
                raise Exception("device %s does not seem to be an usb-stick." % (devPath))
            if FmUtil.getBlkDevSize(devPath) < diskMinSizeInGb * 1024 * 1024 * 1024:
                raise Exception("device %s needs to be at least %d GB." % (devPath, diskMinSizeInGb))
            if FmUtil.isMountPoint(devPath):
                raise Exception("device %s or any of its partitions is already mounted, umount it first." % (devPath))
        elif re.fullmatch("/dev/sr.*", devPath) is not None:
            pass
        else:
            raise Exception("target is not supported")

        # prepare
        self.infoPrinter.printInfo(">> Preparing...")
        machine = None
        wdirAssistOsAmd64 = None
        wdirAssistOsArm64 = None
        wdirStage4GentooAmd64 = None
        wdirStage4GentooArm64 = None
        wdirStage4WinXp = None
        wdirStage4Win7 = None
        if True:
            self.param.basicCheck()

            machine = strict_hwcfg.probe()

            # modify dynamic config
            dcm = DynCfgModifier()
            dcm.updateMirrors()
            dcm.updateParallelism(machine)
            dcm.updateCcache()

            # always use cache directory, (not bUseCache) means "don't reuse cache directory content and refresh cache directory"
            os.makedirs(FmConst.stage4CacheDir, exist_ok=True)
            if bUseCache:
                def __getStage4(path, arch, workDirClass):
                    if os.path.exists(path):
                        wdir = workDirClass(path)
                        if wdir.is_build_finished():
                            if arch is None or wdir.get_arch() == arch:
                                return wdir
                    return None

                wdirAssistOsAmd64 = __getStage4(FmConst.stage4AssistOsAmd64CacheDir, "amd64", gstage4.WorkDir)
                wdirAssistOsArm64 = __getStage4(FmConst.stage4AssistOsArm64CacheDir, "arm64", gstage4.WorkDir)
                if bWithStage4:
                    wdirStage4GentooAmd64 = __getStage4(FmConst.stage4GentooAmd64CacheDir, "amd64", gstage4.WorkDir)
                    wdirStage4GentooArm64 = __getStage4(FmConst.stage4GentooArm64CacheDir, "arm64", gstage4.WorkDir)
                    wdirStage4WinXp = __getStage4(FmConst.stage4WinXpCacheDir, None, wstage4.WorkDir)
                    wdirStage4Win7 = __getStage4(FmConst.stage4Win7CacheDir, None, wstage4.WorkDir)

            print("")

        # update overlay database if needed
        cloudDb = None
        if bWithStage4 and (wdirStage4GentooAmd64 is None or wdirStage4GentooArm64 is None):
            self.infoPrinter.printInfo(">> Updating overlay database...")
            cloudDb = CloudOverlayDb(allowMirror=False)
            cloudDb.update()
            print("")

        # create neccessary builders
        assistOsBuilder = None
        stage4GentooBuilder = None
        stage4WinXpBuilder = None
        stage4Win7Builder = None
        if wdirAssistOsAmd64 is None or wdirAssistOsArm64 is None:
            assistOsBuilder = AssistOsBuilder(self.infoPrinter, machine, True, FmConst.assistDiskName)
        if bWithStage4 and (wdirStage4GentooAmd64 is None or wdirStage4GentooArm64 is None):
            stage4GentooBuilder = Stage4GentooBuilder(self.infoPrinter, cloudDb, machine)
        if bWithStage4 and wdirStage4WinXp is None:
            stage4WinXpBuilder = Stage4WinXpBuilder(self.infoPrinter, self.param.tmpDirOnHdd)
        if bWithStage4 and wdirStage4Win7 is None:
            stage4Win7Builder = Stage4Win7Builder(self.infoPrinter, self.param.tmpDirOnHdd)

        # download files if neccessary
        if assistOsBuilder is not None or stage4GentooBuilder is not None or stage4WinXpBuilder is not None or stage4Win7Builder is not None:
            with self.infoPrinter.printInfoAndIndent(">> Downloading files..."):
                if stage4GentooBuilder is not None:
                    stage4GentooBuilder.downloadFiles()
                if stage4WinXpBuilder is not None:
                    stage4WinXpBuilder.downloadFiles()
                if stage4Win7Builder is not None:
                    stage4Win7Builder.downloadFiles()
                if assistOsBuilder is not None:
                    assistOsBuilder.downloadFiles()
                print("")

        if bWithStage4:
            if wdirStage4GentooAmd64 is not None:
                self.infoPrinter.printInfo(">> Using cache for Gentoo Linux (%s) stage4..." % (FmUtil.getArchName("amd64")))
            else:
                with self.infoPrinter.printInfoAndIndent(">> Building Gentoo Linux (%s) stage4..." % (FmUtil.getArchName("amd64"))):
                    wdirStage4GentooAmd64 = stage4GentooBuilder.build("amd64", FmConst.stage4GentooAmd64CacheDir)
            print("")

            # if stage4GentooArm64 is not None:
            #     self.infoPrinter.printInfo(">> Using cache for Gentoo Linux (%s) stage4..." % (FmUtil.getArchName("arm64")))
            # else:
            #     with self.infoPrinter.printInfo(">> Building Gentoo Linux (%s) stage4..." % (FmUtil.getArchName("arm64"))):
            #         stage4GentooArm64 = stage4GentooBuilder.build("arm64", FmConst.stage4GentooArm64CacheDir)
            # print("")

            # if stage4WinXp is not None:
            #     self.infoPrinter.printInfo(">> Using cache for Windows XP (%s) stage4..." % (FmUtil.getArchName("i386")))
            # else:
            #     with self.infoPrinter.printInfoAndIndent(">> Building Windows XP (%s) stage4..." % (FmUtil.getArchName("i386"))):
            #         stage4WinXp = stage4WinXpBuilder.build(FmConst.stage4WinXpCacheDir)
            # print("")

            # if stage4Win7 is not None:
            #     self.infoPrinter.printInfo(">> Using cache for Windows 7 (%s) stage4..." % (FmUtil.getArchName("amd64")))
            # else:
            #     with self.infoPrinter.printInfoAndIndent(">> Building Windows 7 (%s) stage4..." % (FmUtil.getArchName("amd64"))):
            #         stage4Win7 = stage4Win7Builder.build(FmConst.stage4Win7CacheDir)
            # print("")

        if wdirAssistOsAmd64 is not None:
            self.infoPrinter.printInfo(">> Using cache for %s (%s)..." % (FmConst.assistDiskName, FmUtil.getArchName("amd64")))
        else:
            with self.infoPrinter.printInfoAndIndent(">> Building %s (%s)..." % (FmConst.assistDiskName, FmUtil.getArchName("amd64"))):
                wdirAssistOsAmd64 = assistOsBuilder.build("amd64", FmConst.stage4AssistOsAmd64CacheDir)
        print("")

        # if assistOsArm64 is not None:
        #     self.infoPrinter.printInfo(">> Using cache for %s (%s)..." % (FmConst.assistDiskName, FmUtil.getArchName("amd64")))
        # else:
        #     with self.infoPrinter.printInfo(">> Building %s (%s)..." % (FmConst.assistDiskName, FmUtil.getArchName("arm64"))):
        #         assistOsArm64 = assistOsBuilder.build("arm64", FmConst.stage4AssistOsArm64CacheDir)
        # print("")

        # export to target
        if devPath.endswith(".iso"):
            self.infoPrinter.printInfo(">> Creating %s..." % (devPath))
        elif re.fullmatch("/dev/sd.*", devPath) is not None:
            self.infoPrinter.printInfo(">> Installing into USB stick %s..." % (devPath))
        elif re.fullmatch("/dev/sr.*", devPath) is not None:
            self.infoPrinter.printInfo(">> Burning CD in %s..." % (devPath))
        else:
            assert False
        assistDiskBuilder = AssistDiskBuilder(FmConst.assistDiskLabel, FmConst.assistDiskName)
        assistDiskBuilder.addAssistOs(wdirAssistOsAmd64)
        # assistDiskBuilder.addAssistOs(assistOsArm64)                  # FIXME
        if bWithStage4:
            assistDiskBuilder.addStage4(wdirStage4GentooAmd64)
            # assistDiskBuilder.addStage4(stage4GentooArm64)            # FIXME
            # assistDiskBuilder.addStage4(stage4WinXp)                  # FIXME
            # assistDiskBuilder.addStage4(stage4Win7)                   # FIXME
        if devPath.endswith(".iso"):
            assistDiskBuilder.exportToIsoFile(devPath)
        elif re.fullmatch("/dev/sd.*", devPath) is not None:
            assistDiskBuilder.exportToUsbStick(devPath)
        elif re.fullmatch("/dev/sr.*", devPath) is not None:
            assert False
        else:
            assert False
        print("")

    def newHost(self, osType, hostname, devPath, bUseCache):
        # prepare
        self.infoPrinter.printInfo(">> Preparing...")
        stage4GentooCacheDirDict = {
            "amd64": FmConst.stage4GentooAmd64CacheDir,
            "arm64": FmConst.stage4GentooArm64CacheDir,
        }
        wdirStage4Gentoo = None
        wdirStage4WinXp = None
        wdirStage4Win7 = None
        if True:
            self.param.basicCheck()

            machine = strict_hwcfg.probe()

            # modify dynamic config
            dcm = DynCfgModifier()
            dcm.updateMirrors()
            dcm.updateParallelism(machine)
            dcm.updateCcache()

            # always use cache directory, (not bUseCache) means "don't reuse cache directory content and refresh cache directory"
            os.makedirs(FmConst.stage4CacheDir, exist_ok=True)
            if bUseCache:
                def __getStage4(path, arch, workDirClass):
                    if os.path.exists(path):
                        wdir = workDirClass(path)
                        if wdir.is_build_finished():
                            if arch is None or wdir.get_arch() == arch:
                                return wdir
                    return None

                if osType == "gentoo":
                    wdirStage4Gentoo = {
                        "amd64": __getStage4(stage4GentooCacheDirDict["amd64"], "amd64", gstage4.WorkDir),
                        "arm64": __getStage4(stage4GentooCacheDirDict["arm64"], "arm64", gstage4.WorkDir),
                    }
                elif osType == "mswin-xp":
                    wdirStage4WinXp = __getStage4(FmConst.stage4WinXpCacheDir, None, wstage4.WorkDir)
                elif osType == "mswin-7":
                    wdirStage4Win7 = __getStage4(FmConst.stage4Win7CacheDir, None, wstage4.WorkDir)
                else:
                    assert False

            print("")

        # check and get target information
        arch = None
        with self.infoPrinter.printInfoAndIndent(">> accessing target host..."):
            # FIXME
            if osType == "gentoo":
                wdirStage4Gentoo = wdirStage4Gentoo[arch]
            elif osType == "mswin-xp":
                pass
            elif osType == "mswin-7":
                pass
            else:
                assert False
            print("")

        # update overlay database if needed
        cloudDb = None
        if osType == "gentoo":
            if wdirStage4GentooAmd64 is None or wdirStage4GentooArm64 is None:
                self.infoPrinter.printInfo(">> Updating overlay database...")
                cloudDb = CloudOverlayDb(allowMirror=False)
                cloudDb.update()
                print("")

        # create neccessary builders
        stage4GentooBuilder = None
        stage4WinXpBuilder = None
        stage4Win7Builder = None
        if osType == "gentoo":
            stage4GentooBuilder = Stage4GentooBuilder(self.infoPrinter, cloudDb, machine) if wdirStage4Gentoo is None else None
        elif osType == "mswin-xp":
            stage4WinXpBuilder = Stage4WinXpBuilder(self.infoPrinter, self.param.tmpDirOnHdd) if wdirStage4WinXp is None else None
        elif osType == "mswin-7":
            stage4Win7Builder = Stage4Win7Builder(self.infoPrinter, self.param.tmpDirOnHdd) if wdirStage4Win7 is None else None
        else:
            assert False

        # download files if neccessary
        if stage4GentooBuilder is not None or stage4WinXpBuilder is not None or stage4Win7Builder is not None:
            with self.infoPrinter.printInfoAndIndent(">> Downloading files..."):
                if stage4GentooBuilder is not None:
                    stage4GentooBuilder.downloadFiles()
                if stage4WinXpBuilder is not None:
                    stage4WinXpBuilder.downloadFiles()
                if stage4Win7Builder is not None:
                    stage4Win7Builder.downloadFiles()
                print("")

        # build
        if stage4GentooBuilder is not None:
            self.infoPrinter.printInfo(">> Using cache for Gentoo Linux (%s) stage4..." % (FmUtil.getArchName(arch)))
            print("")
        else:
            with self.infoPrinter.printInfoAndIndent(">> Building Gentoo Linux (%s) stage4..." % (FmUtil.getArchName(arch))):
                wdirStage4Gentoo = stage4GentooBuilder.build(arch, stage4GentooCacheDirDict[arch])
            print("")

        # flush
        with self.infoPrinter.printInfoAndIndent(">> Flushing..."):
            builder.flush(self.infoPrinter)
            print("")

        print("Done. Host \"%s\" should be usable after rebooting finishes." % (hostname))
