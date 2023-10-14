#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import bbki
import json
import pathlib
import platform
import strict_hdds
from fm_param import FmConst
from fm_util import FmUtil


class BbkiWrapper:

    @staticmethod
    def getKernelVersionInfo(layout):
        cfg = BbkiConfig(layout)
        if layout is not None:
            obj = bbki.Bbki(cfg)
        else:
            obj = bbki.Bbki(cfg)
        try:
            be = obj.get_newest_boot_entry()
            if be is not None:
                return (be.ver, {x: be.get_kernel_addon_version(x) for x in be.get_kernel_addons()})
            else:
                return None
        finally:
            obj.dispose()

    def __init__(self, layout, kernelVerInfo=None):
        if layout is not None:
            if layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_EFI:
                cfg = BbkiConfig(layout, kernelVerInfo, bbki.BootMode.EFI)
            elif layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_BIOS:
                cfg = BbkiConfig(layout, kernelVerInfo, bbki.BootMode.BIOS)
            else:
                assert False
            self._bbkiObj = bbki.Bbki(cfg)
        else:
            assert kernelVerInfo is None
            cfg = BbkiConfig(layout)
            self._bbkiObj = bbki.Bbki(cfg)

    def dispose(self):
        return self._bbkiObj.dispose()

    @property
    def arch(self):
        return self._bbkiObj.arch

    @property
    def rescue_os_spec(self):
        return self._bbkiObj.rescue_os_spec

    def isRescueOsInstalled(self):
        return os.path.exists(self._bbkiObj.rescue_os_spec.root_dir)

    def isStable(self):
        return self._bbkiObj.get_stable_flag()

    def get_pending_boot_entry(self):
        return self._bbkiObj.get_pending_boot_entry()

    def get_kernel_version(self):
        return self._bbkiObj.get_kernel_version()

    def fetchKernel(self):
        return self._bbkiObj.fetch_kernel()

    def fetchKernelAddon(self, name):
        return self._bbkiObj.fetch_kernel_addon(name)

    def getKernelInstaller(self):
        return self._bbkiObj.get_kernel_installer()

    def updateInitramfs(self):
        beList = self._bbkiObj.get_boot_entries()
        if len(beList) == 0:
            raise Exception("no boot entry")
        if len(beList) > 1:
            raise Exception("multiple boot entries")
        updater = self._bbkiObj.get_kernel_updater(beList[0])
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

    def updateBootloaderAfterRescueOsChange(self):
        self._bbkiObj.update_bootloader()

    def updateBootloaderAfterCleaning(self):
        self._bbkiObj.update_bootloader()

    def check_config(self, autofix=False, error_callback=None):
        return self._bbkiObj.check_config(autofix, error_callback)

    def check_boot_entry_files(self, autofix=False, error_callback=None):
        return self._bbkiObj.check_boot_entry_files(autofix, error_callback)

    def clean_boot_entry_files(self, pretend=False):
        return self._bbkiObj.clean_boot_entry_files(pretend)

    def getAuxOsInfo(self):
        if not FmConst.supportOsProber:
            return []

        ret = []
        for line in FmUtil.cmdCall("os-prober").split("\n"):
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

    def __init__(self, layout, kernelVerInfo=None, bootMode=None):
        cfgdir = "/etc/bbki"

        if layout is not None:
            self._mpList = [bbki.HostMountPoint(x.mountpoint, x.device, x.fstype, x.opts) for x in layout.get_mount_params()]
        else:
            self._mpList = None

        self._profileDir = os.path.join(cfgdir, "profile")
        self._profileKernelFile = os.path.join(self._profileDir, "bbki.kernel")
        self._profileKernelAddonDir = os.path.join(self._profileDir, "bbki.kernel_addon")
        self._profileOptionsFile = os.path.join(self._profileDir, "bbki.options")
        self._profileMaskDir = os.path.join(self._profileDir, "bbki.mask")

        self._cfgKernelFile = os.path.join(cfgdir, "bbki.kernel")
        self._cfgKernelAddonDir = os.path.join(cfgdir, "bbki.kernel_addon")
        self._cfgOptionsFile = os.path.join(cfgdir, "bbki.options")
        self._cfgMaskDir = os.path.join(cfgdir, "bbki.mask")

        if kernelVerInfo is None:
            self._kernelVer, self._kernelAddonVerDict = (None, {})
        else:
            self._kernelVer, self._kernelAddonVerDict = kernelVerInfo

        self._bootMode = bootMode

        self._tKernelType = None
        self._tKernelParams = None
        self._tKernelAddonDict = None       # dict<addon-name,addon-params>
        self._tOptions = None
        self._tMaskBufList = None

    @property
    def cache_dir(self):
        return "/var/cache/bbki"

    @property
    def cache_distfiles_dir(self):
        return os.path.join(self.cache_dir, "distfiles")

    @property
    def cache_distfiles_ro_dir_list(self):
        return []

    @property
    def tmp_dir(self):
        return "/var/tmp/bbki"

    @property
    def arch(self):
        return platform.machine()

    @property
    def kernel_type(self):
        self._filltKernel()
        return self._tKernelType

    @property
    def boot_mode(self):
        return self._bootMode

    @property
    def kernel_addons(self):
        self._filltKernelAddon()
        return sorted(self._tKernelAddonDict.keys())

    def get_build_variable(self, var_name):
        self._filltOptions()
        return self._tOptions["make"].get(var_name, "")

    def get_kernel_params(self):
        self._filltKernel()
        return self._tKernelParams

    def get_kernel_addon_params(self, name):
        self._filltKernelAddon()
        return self._tKernelAddonDict[name]

    def get_initramfs_params(self):
        return {}

    def get_system_init(self):
        self._filltOptions()

        if self._tOptions["system"]["init"] == "auto-detect":
            if os.path.exists("/sbin/openrc-init"):
                return bbki.SystemInit(bbki.SystemInit.Type.OPENRC)
            if os.path.exists("/usr/lib/systemd/systemd"):
                return bbki.SystemInit(bbki.SystemInit.Type.SYSTEMD)
            else:
                raise Exception("auto detect system init failed")

        if self._tOptions["system"]["init"] == bbki.SystemInit.Type.SYSVINIT.value:
            return bbki.SystemInit(bbki.SystemInit.Type.SYSVINIT)

        if self._tOptions["system"]["init"] == bbki.SystemInit.Type.OPENRC.value:
            return bbki.SystemInit(bbki.SystemInit.Type.OPENRC)

        if self._tOptions["system"]["init"] == bbki.SystemInit.Type.SYSTEMD.value:
            return bbki.SystemInit(bbki.SystemInit.Type.SYSTEMD)

        if self._tOptions["system"]["init"].startswith("/"):
            return bbki.SystemInit(bbki.SystemInit.Type.CUSTOM, self._tOptions["system"]["init"])

        assert False

    def get_mount_points(self):
        return self._mpList

    def get_remount_boot_rw(self):
        self._filltOptions()
        return self._tOptions["system"]["remount-boot-rw"]

    def get_bootloader_extra_time(self):
        self._filltOptions()
        return self._tOptions["bootloader"]["wait-time"]

    def get_kernel_extra_init_cmdline(self):
        self._filltOptions()
        return self._tOptions["kernel"]["init-cmdline"]

    # def test_version_mask(self, item_fullname, item_verstr):
    #     for buf in self._tMaskBufList:
    #         m = re.search("^>%s-(.*)$" % (item_fullname), buf, re.M)
    #         if m is not None:
    #             if Util.compareVerstr(item_verstr, m.group(1)) > 0:
    #                 return False
    #     return True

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
                    ret = (bbki.KernelType(m.group(1)), {})
                else:
                    ret = (bbki.KernelType(m.group(1)), self._parseParameters("kernel", m.group(3)))

            if ret is None:
                raise Exception("no valid content in %s" % (filepath))

            return ret

        fullfnList = [
            self._profileKernelFile,   # step1: use /etc/bbki/profile/bbki.*
            self._cfgKernelFile,       # step2: use /etc/bbki/bbki.*
        ]
        for fullfn in fullfnList:
            if os.path.exists(fullfn):
                self._tKernelType, self._tKernelParams = __parseFromFile(fullfn)

        if "version" not in self._tKernelParams:
            self._tKernelParams["version"] = self._kernelVer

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
            self._profileKernelAddonDir,   # step1: use /etc/bbki/profile/bbki.*
            self._cfgKernelAddonDir,       # step2: use /etc/bbki/bbki.*
        ]
        self._tKernelAddonDict = {}
        for dirPath in dirList:
            if not os.path.exists(dirPath):
                continue
            for fn in os.listdir(dirPath):
                for addonName, addonParams, bAdd in __parseFromFile(os.path.join(dirPath, fn)):
                    if bAdd:
                        self._tKernelAddonDict[addonName] = addonParams
                        if "version" not in self._tKernelAddonDict[addonName]:
                            self._tKernelAddonDict[addonName]["version"] = self._kernelAddonVerDict.get(addonName, None)
                    else:
                        self._tKernelAddonDict.pop(addonName)

    def _filltOptions(self):
        if self._tOptions is not None:
            return

        # default value
        self._tOptions = {
            "bootloader": {
                "wait-time": 0,
            },
            "kernel": {
                "init-cmdline": "",
            },
            "system": {
                "init": "auto-detect",
                "remount-boot-rw": True,
            },
            "make": {
            },
        }

        # read from config file
        fileList = [
            self._profileOptionsFile,   # step1: use /etc/bbki/profile/bbki.*
            self._cfgOptionsFile,       # step2: use /etc/bbki/bbki.*
        ]
        for filePath in fileList:
            if not os.path.exists(filePath):
                continue
            with open(filePath) as f:
                data = json.load(f)
                self._tOptions["bootloader"].update(data.get("bootloader", {}))
                self._tOptions["kernel"].update(data.get("kernel", {}))
                self._tOptions["system"].update(data.get("system", {}))
                self._tOptions["make"].update(data.get("make", {}))

        # check
        try:
            v = int(self._tOptions["bootloader"]["wait-time"])
            if not (0 <= v <= 3600):
                raise Exception("invalid value of BBKI option bootloader/wait-time")
        except ValueError:
            raise Exception("invalid value of BBKI option bootloader/wait-time")

        # check
        v = self._tOptions["system"]["init"]
        if v != "auto-detect" and v not in [bbki.SystemInit.Type.SYSVINIT.value, bbki.SystemInit.Type.OPENRC.value, bbki.SystemInit.Type.SYSTEMD.value] and not v.startswith("/"):
            raise Exception("invalid value of BBKI option system/init")

    def _filltMaskBufList(self):
        if self._tMaskBufList is not None:
            return

        self._tMaskBufList = []

        dirList = [
            self._profileMaskDir,   # step1: use /etc/bbki/profile/bbki.*
            self._cfgMaskDir,       # step2: use /etc/bbki/bbki.*
        ]
        for dirPath in dirList:
            if not os.path.exists(dirPath):
                continue
            for fn in os.listdir(dirPath):
                with open(os.path.join(dirPath, fn), "r") as f:
                    self._tMaskBufList.append(f.read())

    def _parseParameters(self, myName, s):
        ret = {}
        for item in s.split(" "):
            tlist = item.split("=")
            if len(tlist) != 2:
                raise Exception("invalid %s parameter" % (myName))
            ret[tlist[0]] = tlist[1]
        return ret


class BbkiBootEntry(bbki.BootEntrySpecBase):

    def __init__(self, kernelParams, kernelAddonParamsDict, kernelVer, kernelAddonVerDict):
        assert kernelAddonParamsDict.keys() == kernelAddonVerDict.keys()

        self._kernelParams = kernelParams
        self._kernelAddonParamsDict = kernelAddonParamsDict

        self._kernelVer = kernelVer
        self._kernelAddonVerDict = kernelAddonVerDict

    @property
    def arch(self):
        return platform.machine()

    @property
    def kernel_type(self):
        return bbki.KenrelType.LINUX

    @property
    def kernel_addons(self):
        return self._kernelAddonVerDict.keys()

    def get_kernel_params(self):
        return self._kernelParams

    def get_kernel_addon_param(self, name):
        return self._kernelAddonParamsDict[name]

    def get_initramfs_params(self):
        return {}

    def get_kernel_version(self):
        return self._kernelVer

    def get_kernel_addon_version(self, name):
        return self._kernelAddonVerDict[name]




class BootDirWriter:

    def __init__(self, layout):
        if layout is not None and layout.name in ["efi-ext4", "efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]:
            self._ctrl = layout.get_bootdir_rw_controller()
            self._origIsWritable = None
        else:
            self._ctrl = None

    def __enter__(self):
        if self._ctrl is not None:
            self._origIsWritable = self._ctrl.is_writable()
            if not self._origIsWritable:
                self._ctrl.to_read_write()
        return self

    def __exit__(self, type, value, traceback):
        if self._ctrl is not None:
            if not self._origIsWritable:
                self._ctrl.to_read_only()
