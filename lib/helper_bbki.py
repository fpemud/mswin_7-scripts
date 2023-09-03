#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import bbki
import pathlib
import strict_hdds
from fm_param import FmConst
from fm_util import FmUtil


class BbkiWrapper:

    def __init__(self, layout):
        if layout is not None:
            if layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_EFI:
                self._bootMode = bbki.BootMode.EFI
            elif layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_BIOS:
                self._bootMode = bbki.BootMode.BIOS
            else:
                assert False
            self._bbkiObj = bbki.Bbki(MyConfig(),
                                      [bbki.HostMountPoint(x.mountpoint, x.device, x.fstype, x.opts) for x in layout.get_mount_params()])
        else:
            self._bootMode = None
            self._bbkiObj = bbki.Bbki(bbki.etcdir_cfg.Config(FmConst.portageCfgDir), [])

    @property
    def repositories(self):
        return self._bbkiObj.repositories

    @property
    def rescue_os_spec(self):
        return self._bbkiObj.rescue_os_spec

    def isStable(self):
        return self._bbkiObj.get_stable_flag()

    def setStable(self, value):
        self._bbkiObj.set_stable_flag(value)

    def get_pending_boot_entry(self):
        return self._bbkiObj.get_pending_boot_entry()

    def installInitramfs(self):
        beList = self._bbkiObj.get_boot_entries()
        if len(beList) == 0:
            raise Exception("no boot entry")
        if len(beList) > 1:
            raise Exception("multiple boot entries")
        self._bbkiObj.install_initramfs(beList[0])

    def updateBootloader(self):
        beList = self._bbkiObj.get_boot_entries()
        if len(beList) == 0:
            raise Exception("no boot entry")
        if len(beList) > 1:
            raise Exception("multiple boot entries")
        self._bbkiObj.install_bootloader(self._bootMode, beList[0], self.getAuxOsInfo(), "")

    def isRescueOsInstalled(self):
        return os.path.exists(self._bbkiObj.rescue_os_spec.root_dir)

    def updateBootloaderAfterRescueOsChange(self):
        self._bbkiObj.update_bootloader()

    def updateBootloaderAfterCleaning(self):
        self._bbkiObj.update_bootloader()

    def check_config(self, autofix=False, error_callback=None):
        return self._bbkiObj.check_config(autofix, error_callback)

    def check_repositories(self, autofix=False, error_callback=None):
        return self._bbkiObj.check_repositories(autofix, error_callback)

    def check_boot_entry_files(self, autofix=False, error_callback=None):
        return self._bbkiObj.check_boot_entry_files(autofix, error_callback)

    def get_kernel_atom(self):
        return self._bbkiObj.get_kernel_atom()

    def get_kernel_addon_atoms(self):
        return self._bbkiObj.get_kernel_addon_atoms()

    def fetch(self, atom):
        return self._bbkiObj.fetch(atom)

    def get_kernel_installer(self, kernel_addon_atom_list):
        return self._bbkiObj.get_kernel_installer(kernel_addon_atom_list)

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
                ret.append(bbki.HostAuxOs(osDesc, osPart, chain))
                continue
            if True:
                ret.append(bbki.HostAuxOs(itemList[1], itemList[0], 1))
                continue
        return ret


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


class MyConfig(bbki.ConfigBase):

    def __init__(self):
        cfgdir = FmConst.portageCfgDir

        self._makeConf = os.path.join(cfgdir, "make.conf")

        self._profileDir = os.path.join(cfgdir, "profile")
        self._profileKernelFile = os.path.join(self._profileDir, "bbki.kernel")
        self._profileKernelAddonDir = os.path.join(self._profileDir, "bbki.kernel_addon")
        self._profileOptionsFile = os.path.join(self._profileDir, "bbki.options")
        self._profileMaskDir = os.path.join(self._profileDir, "bbki.mask")

        self._cfgKernelFile = os.path.join(cfgdir, "bbki.kernel")
        self._cfgKernelAddonDir = os.path.join(cfgdir, "bbki.kernel_addon")
        self._cfgOptionsFile = os.path.join(cfgdir, "bbki.options")
        self._cfgMaskDir = os.path.join(cfgdir, "bbki.mask")

        self._dataDir = FmConst.bbkiDataDir
        self._dataRepoDir = os.path.join(self._dataDir, "repo")

        self._cacheDir = FmConst.bbkiCacheDir
        self._cacheDistfilesDir = os.path.join(self._cacheDir, "distfiles")
        self._cacheDistfilesRoDirList = []

        self._tmpDir = FmConst.bbkiTmpDir

        # validate and fill cache
        self._tKernelAddonNameList = None
        self._filltKernelAddonNameList()

    @property
    def data_repo_dir(self):
        return self._dataRepoDir

    @property
    def cache_distfiles_dir(self):
        return self._cacheDistfilesDir

    @property
    def cache_distfiles_ro_dir_list(self):
        return self._cacheDistfilesRoDirList

    @property
    def tmp_dir(self):
        return self._tmpDir

    def get_build_variable(self, var_name):
        return _MakeConfFile.get_variable_from_file(self._makeConf, var_name)

    def get_kernel_type(self):
        return bbki.KernelType.LINUX

    def get_kernel_addon_names(self):
        return self._tKernelAddonNameList

    def get_system_init(self):
        return bbki.SystemInit(bbki.SystemInit.TYPE_SYSTEMD, "/usr/lib/systemd/systemd")

    def get_remount_boot_rw(self):
        return True

    def get_bootloader_extra_time(self):
        return 0

    def get_kernel_extra_init_cmdline(self):
        return ""

    def test_version_mask(self, item_fullname, item_verstr):
        return True

    def check_against_repositories(self, repositories, autofix, error_callback):
        pass

    def _filltKernelAddonNameList(self):
        assert self._tKernelAddonNameList is None

        dirList = [
            self._profileKernelAddonDir,   # step1: use /etc/bbki/profile/bbki.*
            self._cfgKernelAddonDir,       # step2: use /etc/bbki/bbki.*
        ]
        self._tKernelAddonNameList = []
        for dirPath in dirList:
            if not os.path.exists(dirPath):
                continue
            for fn in os.listdir(dirPath):
                for addonName, bAdd in KernelAddonFile.parse_from_file("linux", os.path.join(dirPath, fn)):
                    if bAdd:
                        self._tKernelAddonNameList.append(addonName)
                    else:
                        self._tKernelAddonNameList.remove(addonName)
        self._tKernelAddonNameList.sort()


class _MakeConfFile:

    # data format: {
    #     "VAR-NAME": "VALUE",
    # }

    @staticmethod
    def get_variable(buf, var_name):
        # Returns variable value, variable value is "" if not found
        # Multiline variable definition is not supported yet

        m = re.search("^%s=\"(.*)\"$" % (var_name), buf, re.MULTILINE)
        if m is None:
            return ""
        varVal = m.group(1)

        while True:
            m = re.search("\\${(\\S+)?}", varVal)
            if m is None:
                break
            varName2 = m.group(1)
            varVal2 = _MakeConfFile.get_variable(buf, varName2)
            if varVal2 is None:
                varVal2 = ""

            varVal = varVal.replace(m.group(0), varVal2)

        return varVal

    @staticmethod
    def get_variable_from_file(filepath, var_name):
        buf = pathlib.Path(filepath).read_text()
        return _MakeConfFile.get_variable(buf, var_name)


class KernelAddonFile:

    # data format: [
    #     (addon-atom-name, enable-or-disable),
    # ]

    @staticmethod
    def generate(kernel_type, data):
        buf = ""
        for name, bAdd in data:
            tlist = name.split("/")
            assert len(tlist) == 2
            assert tlist[0] == kernel_type + "-addon"
            buf += "%s%s\n" % ("" if bAdd else "-", name)
        return buf

    @staticmethod
    def generate_file(kernel_type, data, filepath):
        assert os.uid() == 0

        buf = KernelAddonFile.generate(kernel_type, data)      # may raise exception
        with open(filepath, "w") as f:
            f.write(buf)
        os.chmod(filepath, 0o0644)

    @staticmethod
    def parse(kernel_type, buf):
        ret = []
        for line in buf.split("\n"):
            line = line.strip()
            if line != "" and not line.startswith("#"):
                bAdd = True
                if line.startswith("-"):
                    bAdd = False
                    line = line[1:]
                tlist = line.split("/")
                if len(tlist) != 2:
                    raise Exception("invalid value of kernel addon atom name")
                if tlist[0] != kernel_type + "-addon":
                    raise Exception("invalid value of kernel addon atom name")
                ret.append((tlist[1], bAdd))
        return ret

    @staticmethod
    def parse_from_file(kernel_type, filepath):
        buf = pathlib.Path(filepath).read_text()
        return KernelAddonFile.parse(kernel_type, buf)
