#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import pathlib
import strict_systemd_cfg
from fm_util import FmUtil


class SwapManager:

    @staticmethod
    def getOnDiskSwapSizeInGb():
        # see: https://opensource.com/article/19/2/swap-space-poll
        # we believe that as long as an on-disk swap exists, it should be ready (have enough capacity) to be used for hibernation
        # zram can always be used if our on-disk swap is not favored due to its (potentially) excessive consumption of disk space, and we think it should be understandable that hibernation is not possible in such cases
        # see also:
        #   https://wiki.manjaro.org/index.php?title=Swap
        while True:
            sz = FmUtil.getPhysicalMemorySizeInGb()
            if sz <= 2:
                ret = sz * 3
                break
            if sz <= 8:
                ret = max(2 * 3, sz * 2)
                break
            if sz <= 64:
                ret = max(8 * 2, sz * 3 // 2)
                break
            ret = max(64 * 3 // 2, sz)
            break

        # with kswap, generally we can use 1/3 of the original size
        return ret // 3

    @staticmethod
    def getInMemorySwapSizeInMb():
        sz = FmUtil.getPhysicalMemorySizeInGb() * 1024
        return max(2048, sz // 10)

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
        if swapSize < self.getOnDiskSwapSizeInGb() * 1024 * 1024 * 1024:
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
            # FIMXE
            assert False

        return True

    def _checkSwapInMemory(self, bAutoFix, errorCallback):
        # zswap must not be enabled
        if FmUtil.readFlagFile("/sys/module/zswap/parameters/enabled", "0") == "0":
            errorCallback("zswap should not be enabled.")
            return False

        swapLink = "/dev/swap"

        # check swap file existence (symlink exists and symlink points to a valid file)
        if not os.path.exists(swapLink) or not os.path.islink(swapLink) or not re.fullmatch("/dev/zram[0-9]+", os.path.abspath(os.readlink(swapLink))):
            if bAutoFix:
                self.__enableSwapInMemory()
            else:
                errorCallback("\"%s\" not found or is invalid." % (swapLink))
                return False

        # check swap file size
        swapSize = int(subprocess.check_output(["zramctl", "-n", "-b", "-o", "DISKSIZE", swapLink], text=True).strip())
        if swapSize < self.getInMemorySwapSizeInMb() * 1024 * 1024:
            if bAutoFix:
                self.__disableSwapInMemory()          # disable and enable so that we re-create a new zram device
                self.__enableSwapInMemory()
            else:
                # don't abort, we may still be able to use this swap file
                errorCallback("\"%s\" has too small zram disk size." % (swapLink))

        swapObj = strict_systemd_cfg.Swap(swap_path=swapLink)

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
            # FIMXE
            assert False

        return True

    def __enableSwapOnDisk(self):
        if not self._layout.has_swap_file():
            self._layout.create_swap_file("%dG" % (self.getOnDiskSwapSizeInGb()))

        FmUtil.writeFlagFile("/sys/module/zswap/parameters/enabled", "1")

        swapObj = strict_systemd_cfg.Swap(swap_path=self._layout.get_swap_file_path())

        if not swapObj.exists():
            swapObj.create()
        if not swapObj.is_enabled():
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
        try:
            subprocess.check_call(["modprobe", "zram"])
            subprocess.check_call(["echo", "lz4", ">", "/sys/block/zram0/comp_algorithm"])
            subprocess.check_call(["echo", str(FmUtil.getSwapSizeInGb() * 1024 * 1024 * 1024), 
                                 ">", "/sys/block/zram0/disksize"])
            subprocess.check_call(["mkswap", "/dev/zram0"])
            subprocess.check_call(["swapon", "/dev/zram0", "-p", "32767"])
        except subprocess.CalledProcessError as e:
            raise Exception(f"Failed to enable zram: {e}")

    def _enable_zswap(self):
        """启用zswap"""
        try:
            subprocess.check_call(["echo", "1", ">", "/sys/module/zswap/parameters/enabled"])
            subprocess.check_call(["echo", "z3fold", ">", "/sys/module/zswap/parameters/zpool"])
            subprocess.check_call(["echo", "lz4", ">", "/sys/module/zswap/parameters/compressor"])
        except subprocess.CalledProcessError as e:
            raise Exception(f"Failed to enable zswap: {e}")


    def enableSwap(self, layout):
        if not layout.has_swap_file():
            layout.create_swap_file("%dG" % (FmUtil.getSwapSizeInGb()))

        serviceName = FmUtil.systemdFindSwapServiceInDirectory("/etc/systemd/system", layout.get_swap_file_path())
        if serviceName is None:
            serviceName = FmUtil.path2SwapServiceName(layout.get_swap_file_path())
            self._createSwapService(layout.get_swap_file_path(), serviceName)

        if FmUtil.systemdIsServiceEnabled(serviceName):
            raise Exception("swap has already been enabled")
        else:
            self._enableSwapService(layout.get_swap_file_path(), serviceName)

    def disableSwap(self, layout):
        if not layout.has_swap_file():
            return

        serviceName = FmUtil.path2SwapServiceName(layout.get_swap_file_path())
        self._disableSwapService(layout.get_swap_file_path(), serviceName)
        self._removeSwapService(layout.get_swap_file_path(), serviceName)

        layout.remove_swap_file()

    def _enableSwapService(self, path, serviceName):
        subprocess.check_call(["systemctl", "enable", serviceName, "--quiet"])

        if self.param.runMode == "normal":
            subprocess.check_call(["systemctl", "start", serviceName])
        elif self.param.runMode == "setup":
            subprocess.check_call(["swapon", path])
        else:
            assert False

    def _disableSwapService(self, path, serviceName):
        bExists = FmUtil.systemdIsServiceExist(serviceName)

        if self.param.runMode == "normal":
            # this is a "close" operation, we should ensure that "systemctl stop" does not fail
            if bExists:
                subprocess.check_call(["systemctl", "stop", serviceName])
        elif self.param.runMode == "setup":
            subprocess.check_call(["swapoff", path])
        else:
            assert False

        # this is a "close" operation, we should ensure that "systemctl disable" does not fail
        if bExists:
            subprocess.check_call(["systemctl", "disable", serviceName, "--quiet"])













import os
import subprocess
import sys


class ZRAMManager:
    def __init__(self, size_mb: int, device_id: int = 0):
        self.size_mb = size_mb
        self.device_id = device_id
        self.device_path = f"/dev/zram{device_id}"
        self.swap_path = "/dev/swap"  # 目标软链接路径

    def _create_device(self):
        """创建或激活 ZRAM 设备"""
        try:
            # 检查设备是否存在，不存在则尝试加载模块并创建
            if not os.path.exists(self.device_path):
                subprocess.run(
                    ["modprobe", "zram", f"num_devices={self.device_id + 1}"],  # 确保至少创建1个设备
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                # 等待设备创建完成
                for _ in range(5):
                    if os.path.exists(self.device_path):
                        break
                    os.sleep(1)
                else:
                    raise FileNotFoundError(f"ZRAM设备 {self.device_path} 未创建")
            
            # 强制激活设备（类似 zramctl -f）
            subprocess.run(
                ["zramctl", "--force", "--size", f"{self.size_mb}M", self.device_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f"ZRAM设备 {self.device_path} 已激活，大小 {self.size_mb}MB")
        
        except subprocess.CalledProcessError as e:
            print(f"创建/激活设备失败: {e}", file=sys.stderr)
            sys.exit(1)

    def _setup_swap(self):
        """创建交换空间并激活"""
        try:
            # 创建软链接（可选，方便统一路径）
            if os.path.exists(self.swap_path):
                os.unlink(self.swap_path)
            os.symlink(self.device_path, self.swap_path)
            print(f"创建软链接 {self.swap_path} -> {self.device_path}")
            
            # 格式化 swap
            subprocess.run(
                ["mkswap", self.device_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f"已格式化 {self.device_path} 为 swap")
            
            # 激活 swap
            subprocess.run(
                ["swapon", self.device_path],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f"已激活 swap: {self.device_path}")
        
        except subprocess.CalledProcessError as e:
            print(f"Swap设置失败: {e}", file=sys.stderr)
            sys.exit(1)

    def release(self):
        """释放资源：停用 swap、删除设备、清理链接"""
        try:
            # 停用 swap
            subprocess.run(
                ["swapoff", self.device_path],
                check=False,  # 忽略错误（可能已停用）
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(f"已停用 swap: {self.device_path}")
            
            # 重置设备（可选，根据需要）
            subprocess.run(
                ["zramctl", "--reset", self.device_path],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            
            # 删除软链接
            if os.path.exists(self.swap_path):
                os.unlink(self.swap_path)
                print(f"已删除软链接 {self.swap_path}")
        
        except Exception as e:
            print(f"资源释放失败: {e}", file=sys.stderr)


def main():
    if len(sys.argv) != 2:
        print(f"用法: {sys.argv[0]} <大小MB>", file=sys.stderr)
        sys.exit(1)
    
    size_mb = int(sys.argv[1])
    if size_mb <= 0:
        print("大小必须为正整数", file=sys.stderr)
        sys.exit(1)
    
    manager = ZRAMManager(size_mb=size_mb)
    
    try:
        manager._create_device()
        manager._setup_swap()
    except SystemExit:
        manager.release()
        sys.exit(1)
    
    # 注册退出时释放资源
    def exit_handler():
        print("\n正在释放资源...")
        manager.release()
    sys.exitfunc = exit_handler


if __name__ == "__main__":
    main()