#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import pathlib
from fm_util import FmUtil


class SwapManager:

    def __init__(self, layout, bSimple):
        self._layout = layout
        self._bSimple = bSimple

    def checkSwap(self, bAutoFix, errorCallback):
        if self._layout.name in ["bios-ext4", "efi-ext4"]:
            self._checkSwapOnDisk(bAutoFix, errorCallback)
        else:
            self._checkSwapInMemory(bAutoFix, errorCallback)

    def _checkSwapOnDisk(self, bAutoFix, errorCallback):
        # check swap file existence
        if not self._layout.has_swap_file():
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap file not found.")
                return

        # check swap file size
        if self.__swapSize() < FmUtil.getRealSwapSize():
            if bAutoFix:
                self.__disableSwapOnDisk()
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap file is too small.")
        try:
            if self.__swapSize() < int(pathlib.Path("/sys/power/image_size").read_text().rstrip("\n")):
                if bAutoFix:
                    self.__disableSwapOnDisk()
                    self.__enableSwapOnDisk()
                else:
                    errorCallback("/sys/power/image_size is larger than swap file.")
        except FileNotFoundError:
            pass

        # check swap service existence
        serviceName = FmUtil.systemdFindSwapServiceInDirectory("/etc/systemd/system", self._layout.get_swap_file_path())
        if serviceName is None:
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap service not found.")
                return

        # swap service should be enabled
        if not FmUtil.systemdIsServiceEnabledSimple(serviceName):
            if bAutoFix:
                self.__enableSwapOnDisk()
            else:
                errorCallback("Swap serivce is not enabled.")

    def _checkSwapInMemory(self, bAutoFix, errorCallback):
        pass

    def __swapSize(self):
        return os.path.getsize(self._layout.get_swap_file_path())

    def __enableSwapOnDisk(self):
        self._layout.create_swap_file("%dG" % (FmUtil.getRealSwapSizeInGb()))

        serviceName = FmUtil.path2SwapServiceName(self._layout.get_swap_file_path())
        if True:
            fullf = os.path.join("/etc/systemd/system", serviceName)
            fileContent = self.__genSwapServFile(self._layout.get_swap_file_path())
            if not os.path.exists(fullf) or pathlib.Path(fullf).read_text() != fileContent:
                pathlib.Path(fullf).write_text(fileContent)




        self._createSwapService(layout.get_swap_file_path(), serviceName)

        if FmUtil.systemdIsServiceEnabled(serviceName):
            raise Exception("swap has already been enabled")
        else:
            self._enableSwapService(layout.get_swap_file_path(), serviceName)




    def __disableSwapOnDisk(self):
        assert False



    def _enable_zram(self):
        """启用zram作为swap"""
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
        FmUtil.forceDelete(os.path.join("/etc/systemd/system", serviceName))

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