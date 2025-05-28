#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import glob
import subprocess
import strict_systemd_cfg
from fm_util import FmUtil


class SwapManager:

    def __init__(self, layout, bSimple):
        self._layout = layout
        self._bSimple = bSimple

    def checkSwap(self, bAutoFix, errorCallback):
        # check swappiness
        if FmUtil.readFlagFile("/proc/sys/vm/swappiness") not in ["0", "1"]:
            # don't abort, we may still be able to use swap
            errorCallback("Swappiness should be 0 or 1.")

        if self._layout.name in ["bios-ext4", "efi-ext4"]:
            if not self._checkSwapOnDisk(bAutoFix, errorCallback):
                return
        else:
            if not self._checkSwapInMemory(bAutoFix, errorCallback):
                return

        if len(strict_systemd_cfg.Swap.find_all()) != 1:
            errorCallback("Redundant swap service found.")

    def _checkSwapOnDisk(self, bAutoFix, errorCallback):
        # our swap space is limited, we have to use zswap
        if not os.path.exists("/sys/module/zswap"):
            errorCallback("zswap is not enabled.")
            return False

        # our swap space is limited, we have to use zstd compressor
        if FmUtil.readFlagFile("/sys/module/zswap/parameters/compressor") != "zstd":
            errorCallback("zswap should use zstd as compressor.")
            return False

        # check swap file existence
        if not self._layout.has_swap_file():
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap file not found.")
                return False

        swapSize = os.path.getsize(self._layout.get_swap_file_path())

        # check swap file size
        if swapSize < FmUtil.getOnDiskSwapSizeInGb() * 1024 * 1024 * 1024:
            if bAutoFix:
                self.__disableSwapOnDisk()            # disable and enable so that we re-create a new swap file
                self.__enableSwapOnDisk()
            else:
                # don't abort, we may still be able to use this swap file
                errorCallback("Swap file is too small.")

        # check swap file size
        if swapSize < int(FmUtil.readFlagFile("/sys/power/image_size", "0")):
            if bAutoFix:
                self.__disableSwapOnDisk()        # disable and enable so that we re-create a new swap file
                self.__enableSwapOnDisk()
            else:
                # don't abort, we may still be able to use this swap file
                errorCallback("Swap file size is smaller than /sys/power/image_size.")

        # check zswap enablement
        if FmUtil.readFlagFile("/sys/module/zswap/parameters/enabled") != "1":
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("zswap is not enabled.")
                return False

        swapObj = strict_systemd_cfg.Swap(swap_path=self._layout.get_swap_file_path())

        # swap service should exist
        if not swapObj.exists():
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap service not found.")
                return False

        # swap service should in /etc
        if not swapObj.get_service_file_path().startswith("/etc"):
            # don't abort, we may still be able to use this swap file
            errorCallback("Swap service should be located in /etc.")

        # swap service should be enabled
        if not swapObj.is_enabled():
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap serivce is not enabled.")
                return False

        # swap service should be started
        if not self._bSimple:
            if FmUtil.systemdIsUnitRunningByDbus(swapObj.service_name):
                if bAutoFix:
                    self.__enableSwapOnDisk()
                else:
                    errorCallback("Swap service is not stared.")
                    return False
        else:
            lineList = subprocess.check_output(["swapon", "-s"], text=True).split("\n")
            if len(lineList) < 3:
                if bAutoFix:
                    self.__enableSwapOnDisk()
                else:
                    errorCallback("Swap service is not stared.")
                    return False
            elif len(lineList) == 3:
                if lineList[1].split()[0] != self._layout.get_swap_file_path():
                    errorCallback("The running swap is invalid.")
                    return False
            else:
                errorCallback("The running swap is invalid.")
                return False

        return True

    def _checkSwapInMemory(self, bAutoFix, errorCallback):
        # zswap must not be enabled
        if FmUtil.readFlagFile("/sys/module/zswap/parameters/enabled", "0") == "0":
            errorCallback("zswap should not be enabled.")
            return False

        # check redundant zram devices
        if glob.glob("/dev/zram*") not in [[], ["/dev/zram0"]]:
            errorCallback("Multiple zram devices exist.")
            return False

        # check swap file existence (symlink exists and symlink points to a valid file)
        if not os.path.exists("/dev/zram0"):
            if bAutoFix:
                self.__enableSwapInMemory()
            else:
                errorCallback('"/dev/zram0" not found.')
                return False

        # check swap file size
        swapSize = int(subprocess.check_output(["zramctl", "-n", "-b", "-o", "DISKSIZE", "/dev/zram0"], text=True).strip())
        if swapSize < FmUtil.getInMemorySwapSizeInMb() * 1024 * 1024:
            if bAutoFix:
                self.__disableSwapInMemory()          # disable and enable so that we re-create a new zram device
                self.__enableSwapInMemory()
            else:
                # don't abort, we may still be able to use this swap file
                errorCallback('"/dev/zram0" has too small zram disk size.')

        swapObj = strict_systemd_cfg.Swap(swap_path="/dev/zram0")

        # swap service should exist
        if not swapObj.exists():
            if bAutoFix:
                self.__enableSwapInMemory()
            else:
                errorCallback("Swap service not found.")
                return False

        # swap service should in /etc
        if not swapObj.get_service_file_path().startswith("/etc"):
            # don't abort, we may still be able to use this swap file
            errorCallback("Swap service should be located in /etc.")

        # swap service should be enabled
        if not swapObj.is_enabled():
            if bAutoFix:
                self.__enableSwapInMemory()
            else:
                errorCallback("Swap serivce is not enabled.")
                return False

        # swap service should be started
        if not self._bSimple:
            if FmUtil.systemdIsUnitRunningByDbus(swapObj.service_name):
                if bAutoFix:
                    self.__enableSwapInMemory()
                else:
                    errorCallback("Swap service is not stared.")
                    return False
        else:
            lineList = subprocess.check_output(["swapon", "-s"], text=True).split()
            if len(lineList) < 3:
                if bAutoFix:
                    self.__enableSwapInMemory()
                else:
                    errorCallback("Swap service is not stared.")
                    return False
            elif len(lineList) == 3:
                if lineList[1].split()[0] != "/dev/ram0":
                    errorCallback("The running swap is invalid.")
                    return False
            else:
                errorCallback("The running swap is invalid.")
                return False

        return True

    def __enableSwapOnDisk(self):
        if not self._layout.has_swap_file():
            self._layout.create_swap_file("%dG" % (FmUtil.getOnDiskSwapSizeInGb()))

        FmUtil.writeFlagFile("/sys/module/zswap/parameters/enabled", "1")

        swapObj = strict_systemd_cfg.Swap(swap_path=self._layout.get_swap_file_path())
        swapObj.create(exist_ok=True)
        swapObj.enable()

        if not self._bSimple:
            subprocess.check_call(["systemctl", "start", swapObj.service_name])
        else:
            subprocess.check_call(["swapon", self._layout.get_swap_file_path()])

    def __disableSwapOnDisk(self):
        swapObj = strict_systemd_cfg.Swap(swap_path=self._layout.get_swap_file_path())
        if swapObj.exists():
            if not self._bSimple:
                subprocess.check_call(["systemctl", "stop", swapObj.service_name])
            else:
                subprocess.check_call(["swapoff", self._layout.get_swap_file_path()])
            swapObj.disable()
            swapObj.remove()

        FmUtil.writeFlagFile("/sys/module/zswap/parameters/enabled", "0")

        self._layout.remove_swap_file()

    def __enableSwapInMemory(self):
        if os.path.exists("/dev/zram0"):
            self.__disableSwapInMemory()

        servObj = strict_systemd_cfg.Service(service_name="zram-swap.service")
        servObj.create(exist_ok=True)
        servObj.enable()

        if not self._bSimple:
            subprocess.check_call(["systemctl", "start", servObj.service_name])
        else:
            subprocess.check_call(["/usr/libexec/op-zram-swap.py", "init"])

    def __disableSwapInMemory(self):
        servObj = strict_systemd_cfg.Service(service_name="zram-swap.service")
        if servObj.exists():
            if not self._bSimple:
                subprocess.check_call(["systemctl", "stop", servObj.service_name])
            servObj.disable()
            servObj.remove()

        # as a "close" action, ensure we are closed
        if os.path.exists("/dev/zram0"):
            subprocess.check_call(["/usr/libexec/op-zram-swap.py", "fini"])
