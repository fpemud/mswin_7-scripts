#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import bbki
import json
import pathlib
import platform
import strict_hdds
import strict_hwcfg
import strict_portage_cfg
from fm_param import FmConst
from fm_util import Util


class BbkiWrapper:

    def __init__(self, machine, layout=None, bootModeStr=None, mountPointJson=None):
        self._cfg = BbkiConfig(machine, layout, bootModeStr, mountPointJson)
        self._bbkiObj = bbki.Bbki(self._cfg)

    def dispose(self):
        return self._bbkiObj.dispose()

    @property
    def cfg(self):
        return self._cfg

    def isStable(self):
        return self._bbkiObj.get_stable_flag()

    def getPendingBootEntry(self):
        return self._bbkiObj.get_pending_boot_entry()

    def getKernelInstaller(self, bootEntrySpec):
        return self._bbkiObj.obtain_kernel_installer(bootEntrySpec)

    def updateInitramfs(self):
        beList = self._bbkiObj.get_boot_entries()
        if len(beList) == 0:
            raise Exception("no boot entry")
        if len(beList) > 1:
            raise Exception("multiple boot entries")
        updater = self._bbkiObj.obtain_kernel_updater(beList[0])
        try:
            updater.update_initramfs()
        finally:
            updater.dispose()

    def updateBootloader(self):
        beList = self._bbkiObj.get_boot_entries()
        if len(beList) == 0:
            raise Exception("no boot entry")
        if len(beList) > 1:
            raise Exception("multiple boot entries")
        self._bbkiObj.install_bootloader(beList[0], self.getAuxOsInfo(), "")

    def setStable(self, value):
        self._bbkiObj.set_stable_flag(value)

    def updateBootloaderAfterCleaning(self):
        self._bbkiObj.update_bootloader()

    def check_config(self, auto_fix=False, error_callback=None):
        return self._bbkiObj.check_config(auto_fix, error_callback)

    def check_boot_entry_files(self, auto_fix=False, error_callback=None):
        return self._bbkiObj.check_boot_entry_files(auto_fix, error_callback)

    def clean_boot_entry_files(self, pretend=False):
        return self._bbkiObj.clean_boot_entry_files(pretend)

    def getAuxOsInfo(self):
        if not FmConst.supportOsProber:
            return []

        ret = []
        for line in Util.cmdCall("os-prober").split("\n"):
            itemList = line.split(":")
            if len(itemList) != 4:
                continue
            if itemList[3] == "linux":
                continue

            if itemList[1].endswith("(loader)"):               # for Microsoft Windows quirks
                m = re.fullmatch("(.*?)([0-9]+)", itemList[0])
                osDesc = itemList[1].replace("(loader)", "").strip()
                osPart = "%s%d" % (m.group(1), int(m.group(2)) + 1)
                chain = 4
                ret.append(bbki.AuxOs(osDesc, bbki.AuxOs.Type.MICROSOFT_WINDOWS, osPart, chain))
                continue
            if True:
                ret.append(bbki.AuxOs(itemList[1], bbki.AuxOs.Type.MICROSOFT_WINDOWS, itemList[0], 1))
                continue
        return ret


class BbkiConfig(bbki.ConfigBase):

    def __init__(self, machine, layout, bootModeStr, mountPointJson):
        if machine is None:
            assert layout is None and bootModeStr is None and mountPointJson is None
        if layout is not None:
            assert bootModeStr is None and mountPointJson is None
        if bootModeStr is not None:
            assert layout is None
        assert (bootModeStr is None) == (mountPointJson is None)

        # self._flags
        if layout is not None or bootModeStr is not None:
            self._flags = bbki.Flags.KERNEL | bbki.Flags.INITRAMFS | bbki.Flags.BOOTLOADER | bbki.Flags.BIOS
        elif self._machine is not None:
            self._flags = bbki.Flags.KERNEL
        else:
            self._flags = 0

        # self._machine
        self._machine = machine

        # self._bootMode
        if layout is not None:
            if layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_BIOS:
                self._bootMode = bbki.BootMode.EFI
            elif layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_EFI:
                self._bootMode = bbki.BootMode.BIOS
            else:
                assert False
        elif bootModeStr is not None:
            if bootModeStr == "efi":
                self._bootMode = bbki.BootMode.EFI
            elif bootModeStr == "bios":
                self._bootMode = bbki.BootMode.BIOS
            else:
                assert False
        else:
            self._bootMode = None

        # self._onlineMountPoints & self._offlineMountPoints
        if layout is not None:
            self._onlineMountPoints = []
            self._offlineMountPoints = []
            for x in layout.get_mount_commands():
                mp = bbki.HostMountPoint(mountpoint=x.mountpoint, dev_path_or_uuid=x.device, fstype=x.fstype, opts=x.opts)
                for disk in mp.underlay_disk.descendants:
                    # note: even offline mountpoint also has "write_safety"
                    if isinstance(disk, bbki.HostDiskScsiHdd) or isinstance(disk, bbki.HostDiskNvmeHdd):
                        hddDevPath = Util.devPathDiskOrPartitionToDisk(disk.dev)
                        c = Util.hwcfgGetComponentByUdevDeviceNode(self._machine, strict_hwcfg.ComponentType.HARDDISK, hddDevPath)
                        if c is None:
                            raise Exception("harddisk \"%s\" has no hardware configuration" % (hddDevPath))
                        if c.get_write_safety() == "safe":
                            pass
                        elif c.get_write_safety() == "safe-uncached":
                            disk.should_disable_write_cache = True
                        elif c.get_write_safety() == "unsafe":
                            pass
                        else:
                            assert False
                self._onlineMountPoints.append(mp)
            for mp in self._onlineMountPoints:
                mp = mp.copy()
                mp.set_offline()
                self._offlineMountPoints.append(mp)
            print(len(self._onlineMountPoints), len(self._offlineMountPoints))
        elif mountPointJson is not None:
            self._onlineMountPoints = None
            self._offlineMountPoints = [bbki.HostMountPoint(**x) for x in json.loads(mountPointJson)]
        else:
            self._onlineMountPoints = None
            self._offlineMountPoints = None

        # option cache
        self._tOptions = None

    @property
    def flags(self):
        return self._flags

    def get_fs_layout(self):
        return bbki.FsLayout()

    def get_build_variable(self, var_name):
        self._filltOptions("make")
        return self._tOptions["make"].get(var_name, "")

    def get_mount_points(self):
        return self._offlineMountPoints

    def get_system_init(self):
        return bbki.SystemInit(bbki.SystemInit.Type.SYSTEMD)

    def get_core_dump_handler(self):
        coreDumpHandlerFullfn = os.path.join(FmConst.libexecDir, "coredump-handler.py")
        return bbki.CoreDumpHandler(bbki.CoreDumpHandler.Type.CUSTOM,
                                    core_pattern="|%s %%P %%u %%g %%s %%t %%h %%e" % (coreDumpHandlerFullfn),
                                    core_pipe_limit="0x7fffffff")

    def get_online_mount_points(self):
        return self._onlineMountPoints

    def get_boot_mode(self):
        return self._bootMode

    def get_bootloader_extra_time(self):
        self._filltOptions("bootloader")
        return self._tOptions["bootloader"]["wait-time"]

    def get_kernel_extra_init_cmdline(self):
        self._filltOptions("kernel")
        return self._tOptions["kernel"]["init-cmdline"]

    def _filltOptions(self, key):
        if key in self._tOptions:
            return

        fileList = [
            self._profileOptionsFile,   # step1: use /etc/portage/profile/bbki.*
            self._cfgOptionsFile,       # step2: use /etc/portage/bbki.*
        ]

        if key == "make":
            self._tOptions["make"] = {}

            # determine parallelism parameters
            jobcountMake, loadavg = Util.portageDetectJobCountAndLoadAverage(self._machine)
            self._tOptions["make"]["MAKEOPTS"] = "--jobs=%d --load-average=%d" % (jobcountMake, loadavg)

            return

        if key == "bootloader":
            self._tOptions["bootloader"] = {
                "wait-time": 0,
            }

            # read from config file
            for filePath in fileList:
                if os.path.exists(filePath):
                    with open(filePath) as f:
                        data = json.load(f)
                        self._tOptions["bootloader"].update(data.get("bootloader", {}))

            # check
            try:
                v = int(self._tOptions["bootloader"]["wait-time"])
                if not (0 <= v <= 3600):
                    raise Exception("invalid value of BBKI option bootloader/wait-time")
            except ValueError:
                raise Exception("invalid value of BBKI option bootloader/wait-time")

        if key == "kernel":
            self._tOptions["kernel"] = {
                "init-cmdline": "",
            }

            # read from config file
            for filePath in fileList:
                if os.path.exists(filePath):
                    with open(filePath) as f:
                        data = json.load(f)
                        self._tOptions["kernel"].update(data.get("bootloader", {}))

        assert False


class BbkiSpecInEtc:

    def __init__(self):
        cfgDir = strict_portage_cfg.PortageConfigDir()

        self._profileDir = os.path.join(cfgDir.path, "profile")
        self._profileKernelFile = os.path.join(self._profileDir, "bbki.kernel")
        self._profileKernelAddonDir = os.path.join(self._profileDir, "bbki.kernel_addon")
        self._profileOptionsFile = os.path.join(self._profileDir, "bbki.options")

        self._cfgKernelFile = os.path.join(cfgDir.path, "bbki.kernel")
        self._cfgKernelAddonDir = os.path.join(cfgDir.path, "bbki.kernel_addon")
        self._cfgOptionsFile = os.path.join(cfgDir.path, "bbki.options")

        self._tKernelType = None
        self._tKernelParams = None
        self._tKernelAddonDict = None       # dict<addon-name,addon-params>

    def get_spec(self):
        self._filltKernel()
        self._filltKernelAddon()

        return bbki.BootEntrySpec({
            "arch": platform.machine(),
            "kernel_type": self._tKernelType,
            "kernel_params": self._tKernelParams,
            "kernel_addon_params": self._tKernelAddonDict,
            "initramfs_params": {},
        })

    def _filltKernel(self):
        if self._tKernelType is not None:
            return

        def __parseFromFile(filepath):
            ret = None

            for i, line in enumerate(pathlib.Path(filepath).read_text().split("\n")):
                line = line.strip()
                if line == "" or line.startswith("#"):
                    continue

                if ret is not None:
                    raise Exception("redundant line %d in %s" % (i + 1, filepath))

                m = re.fullmatch("(\\S+)( +(.*))?", line)
                if m is None:
                    raise Exception("invalid line %d in %s" % (i + 1, filepath))

                if m.group(2) is None:
                    ret = (m.group(1), {})
                else:
                    ret = (m.group(1), self._parseParameters("kernel", m.group(3)))

            if ret is None:
                raise Exception("no valid content in %s" % (filepath))

            return ret

        fullfnList = [
            self._profileKernelFile,   # step1: use /etc/portage/profile/bbki.*
            self._cfgKernelFile,       # step2: use /etc/portage/bbki.*
        ]
        for fullfn in fullfnList:
            if os.path.exists(fullfn):
                self._tKernelType, self._tKernelParams = __parseFromFile(fullfn)

    def _filltKernelAddon(self):
        if self._tKernelAddonDict is not None:
            return

        def __parseFromFile(filepath):
            ret = []

            for i, line in enumerate(pathlib.Path(filepath).read_text().split("\n")):
                line = line.strip()
                if line == "" or line.startswith("#"):
                    continue

                if line.startswith("-"):
                    line = line[1:]
                    if " " in line:
                        raise Exception("invalid line %d in %s" % (i + 1, filepath))
                    ret.append((line, False))
                    continue

                m = re.fullmatch("(\\S+)( +(.*))?", line)
                if m is None:
                    raise Exception("invalid line %d in %s" % (i + 1, filepath))

                if m.group(2) is None:
                    ret.append((m.group(1), {}, True))
                else:
                    ret.append((m.group(1), self._parseParameters("kernel addon", m.group(3)), True))

            return ret

        dirList = [
            self._profileKernelAddonDir,   # step1: use /etc/portage/profile/bbki.*
            self._cfgKernelAddonDir,       # step2: use /etc/portage/bbki.*
        ]
        self._tKernelAddonDict = {}
        for dirPath in dirList:
            if not os.path.exists(dirPath):
                continue
            for fn in os.listdir(dirPath):
                for addonName, addonParams, bAdd in __parseFromFile(os.path.join(dirPath, fn)):
                    if bAdd:
                        self._tKernelAddonDict[addonName] = addonParams
                    else:
                        self._tKernelAddonDict.pop(addonName)

    def _parseParameters(self, myName, s):
        ret = {}

        for item in s.split(" "):
            tlist = item.split("=")
            if len(tlist) == 1:
                ret[item] = None
            elif len(tlist) == 2:
                if tlist[1].startswith("\"") or tlist[1].endswith("\""):
                    if not (tlist[1].startswith("\"") and tlist[1].endswith("\"")):
                        raise Exception("invalid %s parameter %s" % (myName, tlist[0]))
                    tlist[1] = tlist[1][1:-1]
                elif tlist[1].startswith("\'") and tlist[1].endswith("\'"):
                    if not (tlist[1].startswith("\'") and tlist[1].endswith("\'")):
                        raise Exception("invalid %s parameter %s" % (myName, tlist[0]))
                    tlist[1] = tlist[1][1:-1]
                else:
                    pass
                ret[tlist[0]] = tlist[1]
            else:
                raise Exception("invalid %s parameter" % (myName))

        return ret
