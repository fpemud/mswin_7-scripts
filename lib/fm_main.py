#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import sys
import shutil
import pyudev
import gstage4
import wstage4
import tarfile
import strict_pgs
import strict_fsh
import strict_hdds
import strict_hwcfg
from datetime import datetime
from fm_util import FmUtil
from fm_util import TmpMount
from fm_param import FmConst
from stage4_gentoo import Stage4GentooBuilder
from stage4_mswin import Stage4WinXpBuilder
from stage4_mswin import Stage4Win7Builder
from helper_dyncfg import DynCfgModifier
from helper_assist_disk import AssistOsBuilder
from helper_assist_disk import AssistDiskBuilder
from helper_bbki import BbkiWrapper
from helper_bbki import BootDirWriter
from helper_pkg_warehouse import EbuildRepositories
from helper_pkg_warehouse import EbuildOverlays
from helper_pkg_warehouse import CloudOverlayDb


class FmMain:

    def __init__(self, param):
        self.param = param
        self.infoPrinter = self.param.infoPrinter

    def doShow(self):
        '''
        >>> Example:

        System status: unstable

        Hardware:
            Unknown hardware
        Main OS:
            Linux (kernel-x86_64-4.4.6)
        Rescue OS:
            Installed
        Auxillary OSes:
            None

        Storage layout:
            Name: efi-bcache-lvm
            ESP partition: /dev/sdc1
            Swap partition: /dev/sdc2 (16.0GiB)
            Cache partition: /dev/sdc3 (102.7GiB)
            LVM PVs: /dev/sda,bcache0 /dev/sdb,bcache16 (total: 8.2TiB)
        Swap:
            Disabled
        Logging:
            To harddisk (/var/log)

        Backend graphics devices:
            /dev/dri/card1 /dev/dri/card2 (total: 16GiB 14.3TFLOPs)

        System users:       root, nobody
        System groups:      root, nobody, nogroup, wheel, users

        Repositories:
            fpemud-overlay    [Dirty]       (Last Update: 2016-01-01 00:00:00)
            local             [Not Exist]

        Overlays:
            wrobel    [Subversion] (https://overlays.gentoo.org/svn/dev/wrobel     )

        Selected packages:
            app-admin/ansible               (repo-gentoo)
            app-misc/sway                   (overlay-uly55e5)
        '''

        if self.param.runMode != "normal":
            print("WARNING: Running in \"%s\" mode!!!" % (self.param.runMode))
            print("")

        self.param.basicCheck()

        if self.param.runMode in ["normal", "setup"]:
            layout = strict_hdds.get_storage_layout()
            machine = strict_hwcfg.probe()
            bbkiObj = BbkiWrapper(layout)

            s = "System status: "
            if bbkiObj.isStable():
                s += "stable"
            else:
                s += "unstable"
            print(s)
            print("")

            print("Hardware:")
            if machine.get_vendor() is not None:
                print("    %s %s" % (machine.get_vendor(), machine.get_model()))
            else:
                print("    DIY PC")
            print("")

            if True:
                print("Main OS:")
                be = bbkiObj.getPendingBootEntry()
                if be is None:
                    be = "None"
                else:
                    be = "Linux (%s)" % (be.postfix)
                print("    %s" % (be))

                print("Rescue OS:")
                if bbkiObj.isRescueOsInstalled():
                    print("    Installed")
                else:
                    print("    Not installed")

                auxOsInfo = bbkiObj.getAuxOsInfo()
                if len(auxOsInfo) > 0:
                    print("Auxillary OSes:")
                    for item in auxOsInfo:
                        sys.stdout.write("    %s:" % (item.name))
                        for i in range(0, 20 - len(item.name)):
                            sys.stdout.write(" ")
                        print(item.partition_path)

                print("")

            if True:
                def __partSize(devpath):
                    sz = FmUtil.getBlkDevSize(devpath)
                    return FmUtil.formatSize(sz)

                print("Storage layout:")
                print("    Name: %s" % (layout.name))
                if layout.name == "bios-ext4":
                    print("    Boot disk: %s" % (layout.boot_disk))
                    print("    Root partititon: %s (%s)" % (layout.dev_rootfs, __partSize(layout.dev_rootfs)))
                elif layout.name == "efi-ext4":
                    print("    Boot disk: %s" % (layout.boot_disk))
                    print("    Root partititon: %s (%s)" % (layout.dev_rootfs, __partSize(layout.dev_rootfs)))
                elif layout.name in ["efi-btrfs"]:
                    print("    Boot disk: %s" % (layout.boot_disk))
                    totalSize = 0
                    pvStrList = []
                    for hddDevPath in layout.get_hdd_list():
                        parti = layout.get_hdd_data_partition(hddDevPath)
                        pvStrList.append("%s" % (parti))
                        totalSize += FmUtil.getBlkDevSize(parti)
                    print("    HDDs: %s (total: %s)" % (" ".join(pvStrList), FmUtil.formatSize(totalSize)))
                elif layout.name == "efi-bcache-btrfs":
                    if layout.get_ssd() is not None:
                        print("    SSD: %s (boot disk)" % (layout.get_ssd()))
                        if layout.get_ssd_swap_partition() is not None:
                            print("    Swap partition: %s (%s)" % (layout.get_ssd_swap_partition(), __partSize(layout.get_ssd_swap_partition())))
                        else:
                            print("    Swap partition: None")
                        print("    Cache partition: %s (%s)" % (layout.get_ssd_cache_partition(), __partSize(layout.get_ssd_cache_partition())))
                    else:
                        print("    SSD: None")
                        print("    Boot disk: %s" % (layout.boot_disk))
                    totalSize = 0
                    pvStrList = []
                    for hddDevPath in layout.get_hdd_list():
                        bcacheDevPath = layout.get_hdd_bcache_dev(hddDevPath)
                        pvStrList.append("%s,%s" % (hddDevPath, bcacheDevPath.replace("/dev/", "")))
                        totalSize += FmUtil.getBlkDevSize(bcacheDevPath)
                    print("    HDDs: %s (total: %s)" % (" ".join(pvStrList), FmUtil.formatSize(totalSize)))
                elif layout.name == "efi-bcachefs":
                    if layout.get_ssd() is not None:
                        print("    SSD: %s (boot disk)" % (layout.get_ssd()))
                        if layout.get_ssd_swap_partition() is not None:
                            print("    Swap partition: %s (%s)" % (layout.get_ssd_swap_partition(), __partSize(layout.get_ssd_swap_partition())))
                        else:
                            print("    Swap partition: None")
                        print("    Cache partition: %s (%s)" % (layout.get_ssd_cache_partition(), __partSize(layout.get_ssd_cache_partition())))
                    else:
                        print("    SSD: None")
                        print("    Boot disk: %s" % (layout.boot_disk))
                    totalSize = 0
                    pvStrList = []
                    for hddDevPath in layout.get_hdd_list():
                        parti = layout.get_hdd_data_partition(hddDevPath)
                        pvStrList.append("%s" % (parti))
                        totalSize += FmUtil.getBlkDevSize(parti)
                    print("    HDDs: %s (total: %s)" % (" ".join(pvStrList), FmUtil.formatSize(totalSize)))
                else:
                    assert False

                print("Swap:")
                if self.param.runMode == "normal":
                    if layout.dev_swap is None:
                        print("    Disabled")
                    else:
                        serviceName = FmUtil.systemdFindSwapServiceInDirectory("/etc/systemd/system", layout.dev_swap)
                        if serviceName is None or not FmUtil.systemdIsServiceEnabled(serviceName):
                            print("    Disabled")
                        else:
                            print("    Enabled (%s)" % (FmUtil.formatSize(layout.get_swap_size())))
                elif self.param.runMode == "setup":
                    print("    Disabled")
                else:
                    assert False

                # FIXME
                print("Logging:")
                if True:
                    print("    To harddisk (/var/log)")

                print("")

            if True:
                ret = FmUtil.findBackendGraphicsDevices()
                if len(ret) > 0:
                    totalMem = 0
                    totalFlopsForFp32 = 0
                    for path in ret:
                        rc = FmUtil.getVendorIdAndDeviceIdByDevNode(path)
                        if rc is None:
                            totalMem = None
                            break
                        info = DevHwInfoDb.getDevHwInfo(rc[0], rc[1])
                        if info is None:
                            totalMem = None
                            break
                        if "mem" not in info or not isinstance(info["mem"], int):
                            totalMem = None
                            break
                        if "fp32" not in info or not isinstance(info["fp32"], int):
                            totalMem = None
                            break
                        totalMem += info["mem"]
                        totalFlopsForFp32 += info["fp32"]

                    totalStr = "unknown"
                    if totalMem is not None:
                        totalStr = "%s %s" % (FmUtil.formatSize(totalMem), FmUtil.formatFlops(totalFlopsForFp32))

                    print("Backend graphics devices:")
                    print("    %s (total: %s)" % (" ".join(ret), totalStr))
                    print("")
        elif self.param.runMode == "prepare":
            bbkiObj = BbkiWrapper(None)

            print("Main OS:")
            be = bbkiObj.get_newest_boot_entry()
            if be is None:
                be = "None"
            else:
                be = "Linux (%s)" % (be.postfix)
            print("    %s" % (be))
            print("")
        else:
            assert False

        with strict_pgs.PasswdGroupShadow() as pgs:
            print("Users:       %s" % (", ".join(pgs.getNormalUserList())))
            print("")

        print("Repositories:")
        repoman = EbuildRepositories()
        repoList = repoman.getRepositoryList()
        if len(repoList) > 0:
            maxLen = FmUtil.strListMaxLen(repoList)
            for repoName in repoList:
                s1 = FmUtil.pad(repoName, maxLen)
                if repoman.isRepoExist(repoName):
                    print("    %s [Good     ] Last Update: %s" % (s1, FmUtil.getDirLastUpdateTime(repoman.getRepoDir(repoName))))
                else:
                    print("    %s [Not Exist]" % (s1))
        else:
            print("    None")
        print("")

        print("Overlays:")
        layman = EbuildOverlays()
        overlayList = layman.getOverlayList()
        if len(overlayList) > 0:
            tlist2 = []
            tlist3 = []
            for lname in overlayList:
                if layman.getOverlayType(lname) == "static":
                    ltype = "Static"
                    lurl = ""
                else:
                    ltype, lurl = layman.getOverlayVcsTypeAndUrl(lname)
                    if ltype == "git":
                        ltype = "Git"
                    elif ltype == "svn":
                        ltype = "Subversion"
                    else:
                        assert False
                tlist2.append(ltype)
                tlist3.append(lurl)
            maxLen1 = FmUtil.strListMaxLen(overlayList)
            maxLen2 = FmUtil.strListMaxLen(tlist2)
            maxLen3 = FmUtil.strListMaxLen(tlist3)
            for i in range(0, len(overlayList)):
                s1 = FmUtil.pad(overlayList[i], maxLen1)
                s2 = FmUtil.pad(tlist2[i], maxLen2)
                s3 = FmUtil.pad(tlist3[i], maxLen3)
                print("    %s [%s %s] Last Update: %s" % (s1, s2, s3, FmUtil.getDirLastUpdateTime(layman.getOverlayDir(overlayList[i]))))
        else:
            print("    None")
        print("")

        print("Selected packages:")
        if True:
            pkgList = FmUtil.portageReadWorldFile(FmConst.worldFile)
            maxLen = max([len(x) for x in pkgList])

            for repoName in repoman.getRepositoryList():
                tempList = []
                for pkg in pkgList:
                    if os.path.exists(os.path.join(repoman.getRepoDir(repoName), pkg)):
                        print("    %s (repo-%s)" % (FmUtil.pad(pkg, maxLen), repoName))
                    else:
                        tempList.append(pkg)
                pkgList = tempList

            for overlayName in layman.getOverlayList():
                tempList = []
                for pkg in pkgList:
                    if os.path.exists(os.path.join(layman.getOverlayDir(overlayName), pkg)):
                        print("    %s (overlay-%s)" % (FmUtil.pad(pkg, maxLen), overlayName))
                    else:
                        tempList.append(pkg)
                pkgList = tempList

            for pkg in pkgList:
                print("    %s" % (pkg))

        return 0

    def doInitialize(self):
        self.param.sysChecker.basicCheck(True)
        return 0

    def doUpdate(self, bUseCache):
        self.param.sysUpdater.update(not bUseCache)
        return 0

    def doClean(self, bPretend):
        self.param.sysCleaner.clean(bPretend)
        return 0

    def doCheck(self, bAutoFix, bMoreHardware, bMoreFs):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        self.param.sysChecker.fullCheck(bAutoFix, bMoreHardware, bMoreFs)
        return 0

    def doStablize(self):
        if self.param.runMode != "normal":
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        self.param.basicCheck()

        self.param.sysUpdater.stablize()

        return 0

    def doHddAdd(self, devpath):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        self.infoPrinter.printInfo(">> Preparing...")
        print("")

        layout = strict_hdds.get_storage_layout()
        if layout is None:
            print("Invalid storage layout.", file=sys.stderr)
            return 1

        if layout.name in ["bios-ext4", "efi-ext4"]:
            raise Exception("storage layout \"%s\" does not support this operation" % (layout.name))
        assert layout.name in ["efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]

        self.infoPrinter.printInfo(">> Adding harddisk...")
        layout.add_disk(devpath)
        print("")

        self.param.sysUpdater.updateAfterHddAddOrRemove(layout, BbkiWrapper(layout))

        return 0

    def doHddRemove(self, devpath):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        self.infoPrinter.printInfo(">> Preparing...")
        print("")

        layout = strict_hdds.get_storage_layout()
        if layout is None:
            print("Invalid storage layout.", file=sys.stderr)
            return 1

        if layout.name in ["bios-ext4", "efi-ext4"]:
            raise Exception("storage layout \"%s\" does not support this operation" % (layout.name))
        assert layout.name in ["efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]

        self.infoPrinter.printInfo(">> Removing harddisk...")
        layout.remove_disk(devpath)
        print("")

        self.param.sysUpdater.updateAfterHddAddOrRemove(layout, BbkiWrapper(layout))

        return 0

    def doEnableSwap(self):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        layout = strict_hdds.get_storage_layout()
        if layout is None:
            print("Invalid storage layout.", file=sys.stderr)
            return 1

        self.param.swapManager.enableSwap(layout)

        if layout.name in ["bios-ext4", "efi-ext4"]:
            swapSizeStr = FmUtil.formatSize(os.path.getsize(layout.dev_swap))
            print("Swap File: %s (size:%s)" % (layout.dev_swap, swapSizeStr))
        elif layout.name in ["efi-bcache-btrfs", "efi-bcachefs"]:
            uuid = pyudev.Device.from_device_file(pyudev.Context(), layout.dev_swap).get("ID_FS_UUID")
            swapSizeStr = FmUtil.formatSize(FmUtil.getBlkDevSize(layout.dev_swap))
            print("Swap Partition: %s (UUID:%s, size:%s)" % (layout.dev_swap, uuid, swapSizeStr))
        else:
            assert False

        return 0

    def doDisableSwap(self):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        layout = strict_hdds.get_storage_layout()
        if layout is None:
            print("Invalid storage layout.", file=sys.stderr)
            return 1

        if layout.dev_swap is None:
            return 0

        self.param.swapManager.disableSwap(layout)
        return 0

    def doAddUser(self, username):
        self.param.userManager.addUser(username)
        return 0

    def doRemoveUser(self, username):
        self.param.userManager.removeUser(username)
        return 0

    def doResetUserPassword(self, username):
        self.param.userManager.resetUserPassword(username)
        return 0

    def doModifyUser(self, username):
        assert False

    def doFlushUser(self, username):
        self.param.userManager.flushUser(username)
        return 0

    def doAddOverlay(self, overlayName, vcsType, url):
        self.infoPrinter.printInfo(">> Preparing...")

        self.param.basicCheck()

        layman = EbuildOverlays()
        if layman.isOverlayExist(overlayName):
            print("The specified overlay has already been installed.", file=sys.stderr)
            return 1

        # update overlay database
        self.infoPrinter.printInfo(">> Updating overlay database...")
        cloudDb = CloudOverlayDb()
        cloudDb.update()
        print("")

        # install overlay
        if vcsType is None or url is None:
            if not cloudDb.hasOverlay(overlayName):
                print("Overlay \"%s\" is not in overlay database, --vcs-type and --url must be specified." % (overlayName), file=sys.stderr)
                return 1
            vcsType, url = cloudDb.getOverlayVcsTypeAndUrl(overlayName)
            self.infoPrinter.printInfo(">> Installing %s overlay \"%s\" from \"%s\"..." % (vcsType, overlayName, url))
        else:
            self.infoPrinter.printInfo(">> Installing overlay...")
        layman.addTransientOverlay(overlayName, vcsType, url)
        print("")

        return 0

    def doRemoveOverlay(self, overlayName):
        self.param.basicCheck()

        layman = EbuildOverlays()
        if not layman.isOverlayExist(overlayName):
            print("Overlay \"%s\" is not installed." % (overlayName), file=sys.stderr)
            return 1

        overlayType = None
        try:
            overlayType = layman.getOverlayType(overlayName)
        except BaseException:
            # allow removing corrupted overlay
            overlayType = "trusted"
        if overlayType == "static":
            print("Overlay \"%s\" is a static overlay." % (overlayName), file=sys.stderr)
            return 1

        layman.removeOverlay(overlayName)
        return 0

    def doEnableOverlayPkg(self, overlayName, pkgName):
        self.param.basicCheck()

        layman = EbuildOverlays()

        if not layman.isOverlayExist(overlayName):
            print("Overlay \"%s\" is not installed." % (overlayName), file=sys.stderr)
            return 1
        if layman.getOverlayType(overlayName) != "transient":
            print("Overlay \"%s\" is not a transient overlay." % (overlayName), file=sys.stderr)
            return 1

        layman.enableOverlayPackage(overlayName, pkgName)
        return 0

    def doDisableOverlayPkg(self, overlayName, pkgName):
        self.param.basicCheck()

        layman = EbuildOverlays()

        if not layman.isOverlayExist(overlayName):
            print("Overlay \"%s\" is not installed." % (overlayName), file=sys.stderr)
            return 1
        if layman.getOverlayType(overlayName) != "transient":
            print("Overlay \"%s\" is not a transient overlay." % (overlayName), file=sys.stderr)
            return 1

        layman.disableOverlayPackage(overlayName, pkgName)
        return 0

    def installPackage(self, packageName, bTest):
        self.param.basicCheck()

        self.param.pkgManager.installPackage(packageName, bTest)
        return 0

    def uninstallPackage(self, packageName):
        self.param.basicCheck()

        self.param.pkgManager.uninstallPackage(packageName)
        return 0

    def installRescueOs(self):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        self.infoPrinter.printInfo(">> Preparing...")
        machine = None
        layout = None
        bbkiObj = None
        targetSysBuilder = None
        if True:
            self.param.basicCheck()

            machine = strict_hwcfg.probe()

            # modify dynamic config
            dcm = DynCfgModifier()
            dcm.updateMirrors()
            dcm.updateParallelism(machine)
            dcm.updateCcache()

            layout = strict_hdds.get_storage_layout()
            bbkiObj = BbkiWrapper(layout)
            targetSysBuilder = AssistOsBuilder(self.infoPrinter, machine, False, "Rescue OS")

            print("")

        self.infoPrinter.printInfo(">> Downloading files...")
        targetSysBuilder.downloadFiles()
        print("")

        self.infoPrinter.printInfo(">> Building Rescue OS...")
        tmpRootfsDir = os.path.join(self.param.tmpDirOnHdd, "rescue-os-rootfs")
        targetSysBuilder.build(FmUtil.getCpuArch(), tmpRootfsDir)
        print("")

        with BootDirWriter(layout):
            self.infoPrinter.printInfo(">> Installing Rescue OS into /boot...")
            if True:
                # create os directory
                FmUtil.forceDelete(bbkiObj.rescue_os_spec.root_dir)
                os.makedirs(bbkiObj.rescue_os_spec.root_dir)

                # place kernel and initramfs
                shutil.copy(os.path.join(tmpRootfsDir, "boot", "vmlinuz"), bbkiObj.rescue_os_spec.kernel_filepath)
                shutil.copy(os.path.join(tmpRootfsDir, "boot", "initramfs.img"), bbkiObj.rescue_os_spec.initrd_filepath)

                # create livecd marker file, genkernel's initrd requires this file
                markerFile = os.path.join(bbkiObj.rescue_os_spec.root_dir, "livecd")
                with open(markerFile, "w") as f:
                    f.write("")

                # generate rootfs squash image
                sqfsFile, _ = FmUtil.makeSquashedRootfsFiles(tmpRootfsDir, bbkiObj.rescue_os_spec.root_dir, exclude=["boot/vmlinuz", "boot/initramfs.img"])

                # generate kernel cmdline file
                if layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_EFI:
                    assert sqfsFile.startswith("/boot")
                    assert markerFile.startswith("/boot")
                    kcmdSqfsFile = sqfsFile[len("/boot"):]
                    kcmdMarkerFile = markerFile[len("/boot"):]
                    # devPath = layout.dev_boot
                elif layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_BIOS:
                    kcmdSqfsFile = sqfsFile
                    kcmdMarkerFile = markerFile
                    # devPath = layout.dev_rootfs
                else:
                    assert False
                with open(bbkiObj.rescue_os_spec.kernel_cmdline_filepath, "w") as f:
                    f.write(" ".join([
                        "root=/dev/ram0",
                        "init=/linuxrc",
                        "looptype=squashfs",
                        "loop=%s" % (kcmdSqfsFile),
                        "cdroot",
                        "cdroot_marker=%s" % (kcmdMarkerFile),
                        "dokeymap",
                        "gk.hw.use-modules_load=1",            # without gk.hw.use-modules_load=1, squashfs module won't load, sucks
                    ]))
                    # "docache",
                    # "cdroot=UUID=%s" % (FmUtil.getBlkDevUuid(devPath)),
            print("")

            self.infoPrinter.printInfo(">> Updating boot-loader...")
            bbkiObj.updateBootloaderAfterRescueOsChange()
            print("")

        return 0

    def uninstallRescueOs(self):
        if self.param.runMode not in ["normal", "setup"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

        self.infoPrinter.printInfo(">> Preparing...")
        layout = None
        bbkiObj = None
        if True:
            self.param.basicCheck()
            layout = strict_hdds.get_storage_layout()
            bbkiObj = BbkiWrapper(layout)
            print("")

        if not bbkiObj.isRescueOsInstalled():
            print("Rescue OS is not installed.", file=sys.stderr)
            return 1

        with BootDirWriter(layout):
            self.infoPrinter.printInfo(">> Uninstalling Rescue OS...")
            FmUtil.forceDelete(bbkiObj.rescue_os_spec.root_dir)
            print("")

            self.infoPrinter.printInfo(">> Updating boot-loader...")
            bbkiObj.updateBootloaderAfterRescueOsChange()
            print("")

        return 0

    def buildAssistDisk(self, devPath, bWithStage4, bUseCache):
        if self.param.runMode not in ["normal"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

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

        return 0

    def newHost(self, osType, hostname, devPath, bUseCache):
        if self.param.runMode not in ["normal"]:
            print("Operation is not supported in \"%s\" mode." % (self.param.runMode), file=sys.stderr)
            return 1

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

    def backup(self, devPath):
        # FIXME: a very simple backup process

        if re.fullmatch("/dev/[a-z]+", devPath) is None:
            raise Exception("invalid backup device %s" % (devPath))

        parti = devPath + "1"
        if not os.path.exists(parti):
            raise Exception("backup partition %s does not exist" % (devPath))
        if FmUtil.isMountPoint(parti):
            raise Exception("%s is already mounted" % (devPath))

        obj = strict_fsh.RootFs()

        wildcards = []
        wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_SYSTEM_CFG))
        wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_SYSTEM_DATA))
        wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_USER))
        wildcards = strict_fsh.deduct_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_USER_CACHE))
        wildcards = strict_fsh.deduct_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_USER_TRASH))

        fileList = obj.wildcards_glob(wildcards)

        with TmpMount(parti) as mp:
            tarfilepath = os.path.join(mp.mountpoint, "backup-%s.tar.gz" % (datetime.now().strftime("%Y%m%d%H%M%S")))
            with tarfile.open(tarfilepath, mode="x") as tf:
                for fullfn in fileList:
                    print(fullfn)
                    tf.add(fullfn, recursive=False)

    def restore(self, devPath):
        assert False
