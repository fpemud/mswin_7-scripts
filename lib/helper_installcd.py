#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import io
import bz2
import shutil
import tarfile
import pycdlib
import gstage4
import gstage4.scripts
import gstage4.repositories
import gstage4.custom_actions
import gstage4.target_features
import wstage4
import wstage4.os_winxp
import wstage4.os_win7
import grub_install
import multiprocessing
from fm_util import FmUtil
from fm_util import CloudCacheGentoo
from fm_util import CloudCacheGentooReleng
from fm_util import CcacheLocalService
from fm_util import PrintLoadAvgThread
from fm_util import TmpMount
from fm_param import FmConst


class InstallCdBuilder:

    DEV_TYPE_ISO = "iso"
    DEV_TYPE_CDROM = "cdrom"
    DEV_TYPE_USB_STICK = "usb-stick"

    def __init__(self, cloudOverlayDb, devType, tmpDir, machine, **kwargs):
        self._cloudOverlayDb = cloudOverlayDb
        self._machine = machine

        self._archDirDict = {
            "amd64": "x86_64",
            "arm64": "arm64",
        }

        self._stage4Info = {
            "gentoo-linux": {
                "amd64": {
                    "subarch": "amd64",
                    "variant": "systemd",
                    "profile": "default/linux/amd64/23.0",
                    "stage3-file": None,
                    "work-dir": os.path.join(tmpDir, "stage4-gentoo-amd64"),
                    "completed": False
                },
                # "arm64": {
                #   "arch": "arm64",
                #   "completed": False
                # },
            },
            "windows-xp": {
                "amd64": {
                    "arch": wstage4.Arch.X86_64,
                    "version": wstage4.Version.WINDOWS_XP,
                    "edition": wstage4.Edition.WINDOWS_XP_PROFESSIONAL,
                    "lang": wstage4.Lang.en_US,
                    "product-id": "windows-xp-professional.x86_64.en-US",
                    "iso": os.path.join(tmpDir, "windows-xp-professional.x86_64.en-us.iso"),
                    "work-dir": wstage4.WorkDir(os.path.join(tmpDir, "stage4-winxp-amd64")),
                    "completed": False,
                },
            },
            "windows-7": {
                "amd64": {
                    "arch": wstage4.Arch.X86_64,
                    "version": wstage4.Version.WINDOWS_7,
                    "edition": wstage4.Edition.WINDOWS_7_ULTIMATE,
                    "lang": wstage4.Lang.en_US,
                    "product-id": "windows-7-ultimate.x86_64.en-us",
                    "iso": os.path.join(tmpDir, "windows-7-ultimate.x86_64.en-US.iso"),
                    "work-dir": wstage4.WorkDir(os.path.join(tmpDir, "stage4-win7-amd64")),
                    "completed": False,
                },
            },
        }

        self._targetSystemInfo = {
            "amd64": {
                "subarch": "amd64",
                "variant": "openrc",
                "stage3-file": None,
                "releng-spec": None,
                "work-dir": os.path.join(tmpDir, "instcd-rootfs-amd64"),
                "completed": False
            },
            # "arm64": {
            #   "arch": "arm64",
            #   "completed": False
            # },
        }

        self._snapshotFile = None

        self._devType = devType
        if self._devType == self.DEV_TYPE_ISO:
            assert len(kwargs) == 3 and "file_path" in kwargs and "disk_name" in kwargs and "disk_label" in kwargs
            self._filePath = kwargs["file_path"]
            self._diskName = kwargs["disk_name"]
            self._diskLabel = kwargs["disk_label"]
            # FIXME: check
        elif self._devType == self.DEV_TYPE_CDROM:
            assert len(kwargs) == 3 and "dev_path" in kwargs and "disk_name" in kwargs and "disk_label" in kwargs
            self._devPath = kwargs["dev_path"]
            self._diskName = kwargs["disk_name"]
            self._diskLabel = kwargs["disk_label"]
            # FIXME: check
        elif self._devType == self.DEV_TYPE_USB_STICK:
            assert len(kwargs) == 3 and "dev_path" in kwargs and "disk_name" in kwargs and "disk_label" in kwargs
            self._devPath = kwargs["dev_path"]
            self._diskName = kwargs["disk_name"]
            self._diskLabel = kwargs["disk_label"]
            if not FmUtil.isBlkDevUsbStick(self._devPath):
                raise Exception("device %s does not seem to be an usb-stick." % (self._devPath))
            if FmUtil.getBlkDevSize(self._devPath) < DEV_MIN_SIZE:
                raise Exception("device %s needs to be at least %d GB." % (self._devPath, DEV_MIN_SIZE_IN_GB))
            if FmUtil.isMountPoint(self._devPath):
                raise Exception("device %s or any of its partitions is already mounted, umount it first." % (self._devPath))
        else:
            assert False

    def getDevType(self):
        return self._devType

    def getArchName(self, arch):
        return self._archDirDict[arch]

    def downloadFiles(self):
        # get gentoo source files
        print("        - Downloading Gentoo Linux files...")
        if True:
            cache = CloudCacheGentoo(FmConst.gentooLinuxCacheDir)
            cache.sync()
            for arch, v in list(self._stage4Info["gentoo-linux"].items()) + list(self._targetSystemInfo.items()):
                assert arch in cache.get_arch_list()
                assert v["subarch"] in cache.get_subarch_list(arch)
            for arch, v in list(self._stage4Info["gentoo-linux"].items()) + list(self._targetSystemInfo.items()):
                try:
                    v["stage3-file"] = cache.get_latest_stage3(arch, v["subarch"], v["variant"], cached_only=True)   # prefer local stage3 file
                except FileNotFoundError:
                    v["stage3-file"] = cache.get_latest_stage3(arch, v["subarch"], v["variant"])
            self._snapshotFile = cache.get_latest_snapshot()                                                         # always use newest snapshot
        if True:
            cache = CloudCacheGentooReleng(FmConst.gentooRelengCacheDir)
            cache.sync()
            for arch, v in self._targetSystemInfo.items():
                v["releng-spec"] = cache.get_spec(arch, v["subarch"], "installcd-stage2-minimal")

        # get windows-xp source files
        print("        - Downloading Microsoft Windows XP files...")
        # os.makedirs(FmConst.mswinCacheDir, exist_ok=True)
        # for arch, v in self._stage4Info["windows-xp"].items():
        #     self._winCache.download(v["product-id"], FmConst.mswinCacheDir, create_product_subdir=True)

        # get windows-7 source files
        print("        - Downloading Microsoft Windows 7 files...")
        # os.makedirs(FmConst.mswinCacheDir, exist_ok=True)
        # for arch, v in self._stage4Info["windows-7"].items():
        #     self._winCache.download(v["product-id"], FmConst.mswinCacheDir, create_product_subdir=True)

    def buildGentooLinuxStage4(self, arch):
        ftFixbug = gstage4.target_features.FixBugs()
        ftKernel = gstage4.target_features.UseBbki()
        ftPortage = gstage4.target_features.UsePortage()
        ftSystemd = gstage4.target_features.UseSystemd()
        ftNoDeprecate = gstage4.target_features.NotUseDeprecatedPackagesAndFunctions()
        ftPreferGnu = gstage4.target_features.PreferGnuAndGpl()
        ftSupportAllTermType = gstage4.target_features.SupportAllTermType()
        ftSshServer = gstage4.target_features.SshServer()
        ftChrony = gstage4.target_features.Chrony(exclusive=True)
        ftNetworkManager = gstage4.target_features.NetworkManager(exclusive=True)
        ftTailorGit = gstage4.target_features.TailorGit(add_items=[
            "http-connection-timeout-extension",
            "robust-extension",
        ])
        ftTailorWget = gstage4.target_features.TailorWget(add_items=[
            "robust-extension",
        ])
        ftTailorRsync = gstage4.target_features.TailorRsync(add_items=[
            "robust-extension",
        ])
        ftFpemudOs = TargetFeatureFpemudOs()

        # step
        print("        - Initializing...")
        c = CcacheLocalService()
        builder = None
        if True:
            s = gstage4.Settings()
            s.program_name = FmConst.programName
            s.log_dir = None
            s.verbose_level = 2
            s.host_cpu_core_count = multiprocessing.cpu_count()
            s.host_memory_size = FmUtil.getPhysicalMemorySize() * 1024 * 1024 * 1024
            s.host_cooling_level = 10 if FmUtil.hwcfgGetFanComponent(self._machine) is not None else 1
            s.host_repo_postsync_patch_source_dir = gstage4.REPO_POSTSYNC_PATCH_SOURCE_DIR
            s.host_distfiles_dir = FmConst.distDir
            if c.is_enabled():
                s.host_ccache_dir = c.get_ccache_dir()

            ts = gstage4.TargetSettings()
            ts.arch = arch
            ts.profile = self._stage4Info["gentoo-linux"][arch]["profile"]
            ftFixbug.update_target_settings(ts)
            ftKernel.update_target_settings(ts)
            ftPortage.update_target_settings(ts)
            ftSystemd.update_target_settings(ts)
            ftNoDeprecate.update_target_settings(ts)
            ftPreferGnu.update_target_settings(ts)
            ftChrony.update_target_settings(ts)
            ftNetworkManager.update_target_settings(ts)
            ftTailorGit.update_target_settings(ts)
            ftTailorWget.update_target_settings(ts)
            ftTailorRsync.update_target_settings(ts)
            ftFpemudOs.update_target_settings(ts)
            if c.is_enabled():
                # we use ccache if host uses ccache
                ts.build_opts.ccache = True

            wdir = self._stage4Info["gentoo-linux"][arch]["work-dir"] = gstage4.WorkDir(self._stage4Info["gentoo-linux"][arch]["work-dir"])

            builder = gstage4.Builder(s, ts, wdir)
            ftKernel.remove_actions(builder)

        # step
        print("        - Extracting seed stage...")
        with gstage4.seed_stages.GentooStage3Archive(*self._stage4Info["gentoo-linux"][arch]["stage3-file"]) as ss:
            builder.action_unpack(ss)

        # step
        print("        - Installing gentoo repository...")
        gentooRepo = gstage4.repositories.GentooSnapshot(self._snapshotFile)
        builder.action_create_gentoo_repository(gentooRepo)

        # step
        print("        - Generating configurations...")
        if True:
            builder.action_init_confdir()

        # step
        print("        - Installing overlays...")
        if True:
            builder.action_create_overlays([
                gstage4.repositories.UserDefinedOverlay("guru", *self._cloudOverlayDb.getOverlayVcsTypeAndUrl("guru")),
                gstage4.repositories.UserDefinedOverlay("mirrorshq-overlay", "git", "https://gitee.com/mirrorshq/gentoo-overlay"),
                gstage4.repositories.UserDefinedOverlay("your-own-os-overlay", "git", "https://gitee.com/your-own-os/gentoo-overlay"),
                gstage4.repositories.UserDefinedOverlay("fpemud-overlay", "git", "https://gitee.com/fpemud/fpemud-overlay"),
            ])

        # step
        with PrintLoadAvgThread("        - Updating world..."):
            worldSet = set()
            worldSet.add("dev-vcs/git")
            worldSet.add("dev-vcs/subversion")
            if c.is_enabled():
                worldSet.add("dev-util/ccache")
            ftPortage.update_world_set(worldSet)
            ftSystemd.update_world_set(worldSet)
            ftSupportAllTermType.update_world_set(worldSet)
            ftSshServer.update_world_set(worldSet)
            ftChrony.update_world_set(worldSet)
            ftNetworkManager.update_world_set(worldSet)

            builder.add_and_run_custom_action("modify_gentoo_repository", ftFpemudOs.get_custom_action_modify_gentoo_repository(gentooRepo.get_datadir_path()))     # FIXME: these 2 modification is from patches-for-gentoo-repository-and-overlays, we should combine them into gstage4 target features
            builder.action_update_world(worldSet)

        # step
        print("        - Enabling services...")
        if True:
            serviceList = []
            ftSshServer.update_service_list(serviceList)
            ftChrony.update_service_list(serviceList)
            ftNetworkManager.update_service_list(serviceList)
            builder.action_enable_services(service_list=serviceList)

        # step
        print("        - Customizing...")
        builder.add_and_run_custom_action("set_root_password", gstage4.custom_actions.SetRootPassword("123456"))
        builder.add_and_run_custom_action("init_fpemud_os", ftFpemudOs.get_custom_action_init_fpemud_os())

        # step
        print("        - Cleaning up...")
        builder.action_cleanup()

        # finish
        builder.finish()
        self._stage4Info["gentoo-linux"][arch]["completed"] = True

    def buildWindowsXpStage4(self, arch):
        # step
        print("        - Initializing...")
        wdir = self._stage4Info["windows-xp"][arch]["work-dir"]
        wdir.initialize()

        s = wstage4.Settings()
        s.program_name = FmConst.programName
        s.verbose_level = 0

        ts = wstage4.os_winxp.TargetSettings()
        ts.arch = self._stage4Info["windows-xp"][arch]["arch"]
        ts.version = self._stage4Info["windows-xp"][arch]["version"]
        ts.edition = self._stage4Info["windows-xp"][arch]["edition"]
        ts.lang = self._stage4Info["windows-xp"][arch]["lang"]

        builder = wstage4.Builder(s, ts, wdir)
        builder.action_prepare(wstage4.os_winxp.LocalWindowsInstallIsoFile(ts.arch, ts.version, ts.edition, ts.lang, self._stage4Info["windows-xp"][arch]["iso"]))

        # step
        print("        - Installing windows...")
        builder.action_install_os()

        # step
        print("        - Installing core applications...")
        builder.action_install_core_applications()

        # step
        print("        - Installing extra applications...")
        builder.action_install_extra_applications()

        # step
        print("        - Customizing...")
        builder.action_customize_system()

        # step
        print("        - Cleaning up...")
        builder.action_cleanup()

        self._stage4Info["windows-xp"][arch]["completed"] = True

    def buildWindows7Stage4(self, arch):
        # step
        print("        - Initializing...")
        wdir = self._stage4Info["windows-7"][arch]["work-dir"]
        wdir.initialize()

        s = wstage4.Settings()
        s.program_name = FmConst.programName
        s.verbose_level = 0

        ts = wstage4.os_win7.TargetSettings()
        ts.arch = self._stage4Info["windows-7"][arch]["arch"]
        ts.version = self._stage4Info["windows-7"][arch]["version"]
        ts.edition = self._stage4Info["windows-7"][arch]["edition"]
        ts.lang = self._stage4Info["windows-7"][arch]["lang"]

        builder = wstage4.Builder(s, ts, wdir)
        builder.action_prepare(wstage4.os_win7.LocalWindowsInstallIsoFile(ts.arch, ts.version, ts.edition, ts.lang, self._stage4Info["windows-7"][arch]["iso"]))

        # step
        print("        - Installing windows...")
        builder.action_install_os()

        # step
        print("        - Installing core applications...")
        builder.action_install_core_applications()

        # step
        print("        - Installing extra applications...")
        builder.action_install_extra_applications()

        # step
        print("        - Customizing...")
        builder.action_customize_system()

        # step
        print("        - Cleaning up...")
        builder.action_cleanup()

        self._stage4Info["windows-7"][arch]["completed"] = True

    def buildTargetSystem(self, arch):
        ftKernel = gstage4.target_features.UseGenkernel(kernel_sources_pkg_atom=self._targetSystemInfo[arch]["releng-spec"].kernel_sources_pkg_atom,
                                                        kernel_config=self._targetSystemInfo[arch]["releng-spec"].kernel_config,
                                                        check_kernel_config_version=True)
        ftPackageManager = gstage4.target_features.UsePortage()
        ftServiceManager = gstage4.target_features.UseOpenrc()
        ftNoDeprecate = gstage4.target_features.NotUseDeprecatedPackagesAndFunctions()
        ftPreferGnu = gstage4.target_features.PreferGnuAndGpl()
        ftSshServer = gstage4.target_features.SshServer()
        ftChrony = gstage4.target_features.Chrony(exclusive=True)
        ftNetworkManager = gstage4.target_features.NetworkManager(exclusive=True)
        ftTailorGit = gstage4.target_features.TailorGit(add_items=[
            "http-connection-timeout-extension",
            "robust-extension",
        ])
        ftTailorWget = gstage4.target_features.TailorWget(add_items=[
            "robust-extension",
        ])
        ftTailorRsync = gstage4.target_features.TailorRsync(add_items=[
            "robust-extension",
        ])
        # ftGettyAutoLogin = gstage4.target_features.GettyAutoLogin()

        # step
        print("        - Initializing...")
        c = CcacheLocalService()
        builder = None
        if True:
            s = gstage4.Settings()
            s.program_name = FmConst.programName
            s.log_dir = None
            s.verbose_level = 0
            s.host_cpu_core_count = multiprocessing.cpu_count()
            s.host_memory_size = FmUtil.getPhysicalMemorySize() * 1024 * 1024 * 1024
            s.host_cooling_level = 10 if FmUtil.hwcfgGetFanComponent(self._machine) is not None else 1
            s.host_repo_postsync_patch_source_dir = gstage4.REPO_POSTSYNC_PATCH_SOURCE_DIR
            s.host_distfiles_dir = FmConst.distDir
            if c.is_enabled():
                s.host_ccache_dir = c.get_ccache_dir()

            ts = gstage4.TargetSettings()
            ts.arch = arch
            ts.profile = self._targetSystemInfo[arch]["releng-spec"].profile
            ftKernel.update_target_settings(ts)
            ftPackageManager.update_target_settings(ts)
            ftServiceManager.update_target_settings(ts)
            ftNoDeprecate.update_target_settings(ts)
            ftPreferGnu.update_target_settings(ts)
            ftChrony.update_target_settings(ts)
            ftNetworkManager.update_target_settings(ts)
            ftTailorGit.update_target_settings(ts)
            ftTailorWget.update_target_settings(ts)
            ftTailorRsync.update_target_settings(ts)
            if c.is_enabled():
                # we use ccache if host uses ccache
                ts.build_opts.ccache = True

            wdir = self._targetSystemInfo[arch]["work-dir"] = gstage4.WorkDir(self._targetSystemInfo[arch]["work-dir"])    # create work directory

            builder = gstage4.Builder(s, ts, wdir)

        # step
        print("        - Extracting seed stage...")
        with gstage4.seed_stages.GentooStage3Archive(*self._targetSystemInfo[arch]["stage3-file"]) as ss:
            builder.action_unpack(ss)

        # step
        print("        - Installing gentoo repository...")
        gentooRepo = gstage4.repositories.GentooSnapshot(self._snapshotFile)
        builder.action_create_gentoo_repository(gentooRepo)

        # step
        print("        - Generating configurations...")
        if True:
            builder.action_init_confdir()

        # step
        print("        - Installing overlays...")
        builder.action_create_overlays([
            gstage4.repositories.UserDefinedOverlay("mirrorshq-overlay", "git", "https://gitee.com/mirrorshq/gentoo-overlay"),
            gstage4.repositories.UserDefinedOverlay("your-own-os-overlay", "git", "https://gitee.com/your-own-os/gentoo-overlay"),
            gstage4.repositories.UserDefinedOverlay("fpemud-overlay", "git", "https://gitee.com/fpemud/fpemud-overlay"),                         # app-admin/fpemud-os-installcd-meta
        ])

        # step
        with PrintLoadAvgThread("        - Updating world..."):
            worldSet = {
                "app-admin/eselect",
                "app-admin/fpemud-os-installcd-meta",
                "app-arch/cpio",
                "app-arch/gzip",
                "app-arch/lz4",
                "app-arch/p7zip",
                "app-arch/unzip",
                "app-arch/zip",
                "app-eselect/eselect-timezone",
                "app-editors/nano",
                "app-misc/mc",
                "app-misc/tmux",
                "dev-lang/python",
                "dev-vcs/git",
                "dev-vcs/subversion",
                "net-misc/rsync",
                "net-misc/wget",
                "sys-apps/dmidecode",
                "sys-apps/lshw",
                "sys-apps/smartmontools",
                "sys-boot/grub",            # also required by boot-chain in USB stick
                "sys-apps/file",
                "sys-apps/hdparm",
                "sys-apps/memtest86+",      # also required by boot-chain in USB stick
                "sys-apps/nvme-cli",
                "sys-apps/sdparm",
                "sys-block/parted",
                "sys-boot/os-prober",
                "sys-devel/bc",
                "sys-fs/bcache-tools",
                "sys-fs/btrfs-progs",
                "sys-fs/dosfstools",
                "sys-fs/e2fsprogs",
                "sys-fs/exfat-utils",
                # "sys-fs/f2fs-tools",      # FIXME: /sbin/sg_write_buffer from sys-fs/f2fs-tools collides with /usr/sbin/sg_write_buffer from sys-apps/sg3_utils under usr-merge
                "sys-fs/lsscsi",
                "sys-fs/mtools",
                # "sys-fs/ntfs3g",          # FIXME: requires FUSE2 which is deprecated
                "sys-kernel/gentoo-sources",
            }
            if c.is_enabled():
                worldSet.add("dev-util/ccache")
            ftKernel.update_world_set(worldSet)
            ftPackageManager.update_world_set(worldSet)
            ftServiceManager.update_world_set(worldSet)
            ftSshServer.update_world_set(worldSet)
            ftChrony.update_world_set(worldSet)
            ftNetworkManager.update_world_set(worldSet)

            builder.action_update_world(worldSet)

        # step
        with PrintLoadAvgThread("        - Building kernel..."):
            builder.action_install_kernel()

        # step
        print("        - Enabling services...")
        if True:
            serviceList = []
            ftSshServer.update_service_list(serviceList)
            ftChrony.update_service_list(serviceList)
            ftNetworkManager.update_service_list(serviceList)
            builder.action_enable_services(serviceList)

        # step
        print("        - Customizing...")
        if True:
            builder.add_and_run_custom_action("set_root_password", gstage4.custom_actions.SetRootPassword("123456"))
            builder.add_and_run_custom_action("remove_usr_src_dir_content", gstage4.custom_actions.RemoveUsrSrcDirectoryContent())

        # step
        print("        - Cleaning up...")
        builder.action_cleanup()

        # finish
        builder.finish()
        self._targetSystemInfo[arch]["completed"] = True

    def exportTargetSystem(self):
        assert all([x["completed"] for x in self._targetSystemInfo.values()])

        if self._devType == self.DEV_TYPE_ISO:
            assert False
        elif self._devType == self.DEV_TYPE_CDROM:
            assert False
        elif self._devType == self.DEV_TYPE_USB_STICK:
            self._exportToUsbStick()
        else:
            assert False

    def _exportToIsoFile(self):
        iso = pycdlib.PyCdlib()
        iso.new(udf="2.60")
        try:
            # add README.TXT
            buf = ""
            buf += 'This disc contains a "UDF" file system and requires an operating system\n'
            buf += 'that supports the ISO-13346 "UDF" file system specification.\n'
            buf = buf.encode("iso8859-1")
            iso.add_fp(io.ByteIO(buf), len(buf), iso_path="/README.TXT")

            # add files
            f = iso.get_udf_facade()
            f.add_directory("/os")
            f.add_directory("/data")

            # add boot files
            pass

            # write
            iso.write(self._devPath)
        finally:
            iso.close()

    def _exportToUsbStick(self):
        # format USB stick and get its UUID
        partDevPath = FmUtil.formatDisk(self._devPath, partitionType="vfat", partitionLabel=self._diskLabel)
        uuid = FmUtil.getBlkDevUuid(partDevPath)
        if uuid == "":
            raise Exception("can not get FS-UUID for %s" % (partDevPath))

        with TmpMount(partDevPath) as mp:
            osDir = os.path.join(mp.mountpoint, "os")
            os.mkdir(osDir)
            dataDir = os.path.join(mp.mountpoint, "data")
            os.mkdir(dataDir)

            # install Gentoo Linux files
            if self._stage4Info["gentoo-linux"]["amd64"]["completed"]:
                srcDir = self._stage4Info["gentoo-linux"]["amd64"]["work-dir"].path
                dstFile = os.path.join(dataDir, "gentoo-linux-amd64.tar.bz2")
                with tarfile.open(dstFile, mode="x:bz2") as tf:
                    tf.add(srcDir, arcname="/")

            # install Windows XP files
            if self._stage4Info["windows-xp"]["amd64"]["completed"]:
                srcFile = self._stage4Info["windows-xp"]["amd64"]["work-dir"].image_filepath
                dstFile = os.path.join(dataDir, "microsoft-windows-xp-amd64.image.bz2")
                with bz2.open(dstFile, "wb") as f:
                    with open(srcFile, "rb") as f2:
                        buf = f2.read(4096)
                        while len(buf) > 0:
                            f.write(buf)
                            buf = f2.read(4096)

            # install Windows 7 files
            if self._stage4Info["windows-7"]["amd64"]["completed"]:
                srcFile = self._stage4Info["windows-7"]["amd64"]["work-dir"].image_filepath
                dstFile = os.path.join(dataDir, "microsoft-windows-7-amd64.image.bz2")
                with bz2.open(dstFile, "wb") as f:
                    with open(srcFile, "rb") as f2:
                        buf = f2.read(4096)
                        while len(buf) > 0:
                            f.write(buf)
                            buf = f2.read(4096)

            # install target system files into usb stick
            bFound = False
            for arch, v in self._targetSystemInfo.items():
                if not v["completed"]:
                    continue

                bFound = True
                sp = v["work-dir"].path
                dstOsDir = os.path.join(osDir, self._archDirDict[arch])

                os.mkdir(dstOsDir)
                shutil.move(os.path.join(sp, "boot", "vmlinuz"), dstOsDir)
                shutil.move(os.path.join(sp, "boot", "initramfs.img"), dstOsDir)
                shutil.copy(os.path.join(sp, "usr", "share", "memtest86+", "memtest.bin"), dstOsDir)
                FmUtil.makeSquashedRootfsFiles(sp, dstOsDir)

                # install grub
                if arch == "amd64":
                    s = grub_install.Source(sp)
                    t = grub_install.Target(grub_install.TargetType.MOUNTED_HDD_DEV, grub_install.TargetAccessMode.W, boot_mount_point=mp)
                    t.install_platform(grub_install.PlatformType.X86_64_EFI, s, removable=True, update_nvram=False)
                    t.install_platform(grub_install.PlatformType.I386_PC, s, rs_codes=False)
                    t.install_data_files(s, locales="*", fonts="*", themes="*")
                elif arch == "arm64":
                    # src = grub_install.Source(base_dir=sp)
                    # dst = grub_install.Target(boot_dir=mp.mountpoint, hdd_dev=self._devPath)
                    # grub_install.install(src, dst, ["arm64_efi"])
                    assert False
                else:
                    assert False

            assert bFound

            # create grub.cfg
            osArchDir = os.path.join("/os", self._archDirDict["amd64"])      # FIXME
            with open(os.path.join(mp.mountpoint, "grub", "grub.cfg"), "w") as f:
                f.write("set default=0\n")
                f.write("set timeout=90\n")
                f.write("set gfxmode=auto\n")
                f.write("\n")

                f.write("insmod efi_gop\n")
                f.write("insmod efi_uga\n")
                f.write("insmod gfxterm\n")
                f.write("insmod all_video\n")
                f.write("insmod videotest\n")
                f.write("insmod videoinfo\n")
                f.write("terminal_output gfxterm\n")
                f.write("\n")

                f.write("menuentry \"Boot %s\" --class gnu-linux --class os {\n" % (self._diskName))
                # f.write("    linux %s/vmlinuz root=/dev/ram0 init=/linuxrc dev_uuid=%s looptype=squashfs loop=%s/rootfs.sqfs cdroot dokeymap docache gk.hw.use-modules_load=1\n" % (osArchDir, uuid, osArchDir))            # without gk.hw.use-modules_load=1, squashfs module won't load, sucks
                f.write("    linux %s/vmlinuz root=/dev/ram0 init=/linuxrc dev_uuid=%s looptype=squashfs loop=%s/rootfs.sqfs cdroot dokeymap gk.hw.use-modules_load=1\n" % (osArchDir, uuid, osArchDir))            # without gk.hw.use-modules_load=1, squashfs module won't load, sucks
                f.write("    initrd %s/initramfs.img\n" % (osArchDir))
                f.write("}\n")
                f.write("\n")

                f.write("menuentry \"Boot existing OS\" --class os {\n")
                f.write("    set root=(hd0)\n")
                f.write("    chainloader +1\n")
                f.write("}\n")
                f.write("\n")

                # FIXME: memtest86+ does not work under UEFI?
                f.write("menuentry \"Run Memtest86+\" {\n")
                f.write("    linux %s/memtest.bin\n" % (osArchDir))
                f.write("}\n")
                f.write("\n")

                # menuentry "Hardware Information (HDT)" {
                #     linux /os/%ARCH%/hdt
                # }

                # Menu
                f.write("menuentry \"Restart\" {\n")
                f.write("    reboot\n")
                f.write("}\n")
                f.write("\n")

                # Menu
                f.write("menuentry \"Power Off\" {\n")
                f.write("    halt\n")
                f.write("}\n")

            # create livecd
            # FIXME: it sucks that genkernel's initrd requires this file
            with open(os.path.join(mp.mountpoint, "livecd"), "w") as f:
                f.write("")


class TargetFeatureFpemudOs:

    class _ModifyEbuildSystemd(gstage4.ScriptInChroot):

        def __init__(self, gentoo_repo_dirpath):
            self._gentooRepoDir = gentoo_repo_dirpath

        def fill_script_dir(self, script_dir_hostpath):
            fullfn = os.path.join(script_dir_hostpath, "main.sh")
            with open(fullfn, "w") as f:
                f.write("#!/bin/sh\n")
                f.write("\n")
                f.write("cd %s\n" % (self._gentooRepoDir))                                          # remove sys-apps/sysvinit dependency
                f.write(r"sed -i '/!sysv-utils\?/d' sys-apps/systemd/*.ebuild" + "\n")
                f.write("ebuild $(ls sys-apps/systemd/*.ebuild | head -n1) manifest\n")
                f.write("\n")
            os.chmod(fullfn, 0o755)

        def get_script(self):
            return "main.sh"

    class _ModifyEbuildStunnel(gstage4.ScriptInChroot):

        def __init__(self, gentoo_repo_dirpath):
            self._gentooRepoDir = gentoo_repo_dirpath

        def fill_script_dir(self, script_dir_hostpath):
            fullfn = os.path.join(script_dir_hostpath, "main.sh")
            with open(fullfn, "w") as f:
                f.write("#!/bin/sh\n")
                f.write("\n")
                f.write("cd %s\n" % (self._gentooRepoDir))                                          # remove symlink /sbin/stunnel
                f.write("sed -i '/dosym/d' net-misc/stunnel/*.ebuild\n")
                f.write("ebuild $(ls net-misc/stunnel/*.ebuild | head -n1) manifest\n")
                f.write("\n")
            os.chmod(fullfn, 0o755)

        def get_script(self):
            return "main.sh"

    def update_target_settings(self, target_settings):
        assert "80-fpemud-os" not in target_settings.pkg_use_files
        assert "80-fpemud-os" not in target_settings.pkg_mask_files

        target_settings.pkg_use_files["80-fpemud-os"] = self._useFileContent.strip("\n") + "\n"

        buf = ""
        buf += self._maskFileContent.strip("\n") + "\n"
        buf += "\n"
        buf += self._maskDeprecatedFileContent.strip("\n") + "\n"
        target_settings.pkg_mask_files["80-fpemud-os"] = buf

    def get_custom_action_modify_gentoo_repository(self, gentoo_repo_dirpath):
        custom_script_list = []
        custom_script_list.append(self._ModifyEbuildSystemd(gentoo_repo_dirpath))
        custom_script_list.append(self._ModifyEbuildStunnel(gentoo_repo_dirpath))
        return gstage4.custom_actions.SimpleCustomAction(*custom_script_list)

    def get_custom_action_init_fpemud_os(self):
        custom_script_list = []

        custom_script_list.append(gstage4.scripts.OneLinerScript("emerge app-admin/fpemud-os-sysman app-admin/fpemud-os-in-focus-db"))

        # FIXME: these files needs to be reverted after install
        s = gstage4.scripts.PlacingFilesScript()
        if os.path.exists("/etc/machine-info"):
            s.append_host_file("/etc/machine-info")
        if os.path.exists("/etc/machine-hwcfg"):
            s.append_host_file("/etc/machine-hwcfg")
        s.append_host_file("/etc/mrget/mrget.conf")
        custom_script_list.append(s)

        # FIXME: maybe theses should be moved into "sysman init"?
        custom_script_list.append(gstage4.scripts.OneLinerScript("ls -l /etc/portage/package.use/*"))
        custom_script_list.append(gstage4.scripts.OneLinerScript("rm -rf /etc/portage/repos.conf/*"))                                       # previous repositories and overlays are not usable anymore
        custom_script_list.append(gstage4.scripts.OneLinerScript("rm -f /etc/portage/package.use/99-autouse"))                              # file content does not comply with fpemud-os-sysman

        custom_script_list.append(gstage4.scripts.OneLinerScript("FPEMUD_OS_PREPARE=1 sysman init"))
        custom_script_list.append(gstage4.scripts.OneLinerScript("FPEMUD_OS_PREPARE=1 sysman update"))
        return gstage4.custom_actions.SimpleCustomAction(*custom_script_list)

    _useFileContent = """
# don't build service files by default (needs gstage4.AddSystemServiceUseFlag)
*/*                                                                                                        -system-service

# lzo and lz4 is mutile exclusive for openvpn
net-vpn/openvpn                                                                                            -lz4

# eliminate /etc/local.d and some other Gentoo features
sys-apps/systemd                                                                                           vanilla

# eliminate /usr/bin/poweroff and friends
sys-apps/systemd                                                                                           -sysv-utils

# enable game expansion pack
games-strategy/command-and-conquer-redalert                                                                counterstrike aftermath
games-strategy/total-annihilation                                                                          core-contingency battle-tactics
"""

    _maskFileContent = """
# do not use wrapper program, which is complex
net-wireless/ndiswrapper
www-plugins/nspluginwrapper

# use gvfs to handle user-mount & auto-mount
sys-apps/pmount
sys-apps/uam
sys-apps/udevil

# use the nscd in glibc
sys-apps/unscd

# use qemu directly, so libvirt is not needed
app-emulation/libvirt

# kerberos is too complex to be used
virtual/krb5

# have a too complex concept, break the simplicity of the whole system
www-apache/pwauth

# I can't change setting for app-i18n/ibus-pinyin (bug?), ibus-sunpinyin, ibus-googlepinyin are good alternatives
app-i18n/ibus-pinyin

# there's no USE flag to make it not depend on sys-libs/libselinux
sys-fs/f2fs-tools

# these packages installs key files in /usr/src, which is bad
dev-cpp/gmock

# tcp-wrappers is not a full-fledged firewall
net-misc/tcp-wrappers

# /usr/bin/dotlock has SGID bit set, why?
net-mail/mailutils

# LVM would be good if it doesn't use config files in /etc
sys-fs/lvm2

# it is a standalone program, somehow conflicts with net-p2p/bitcoind
#net-p2p/bitcoin-qt

# we should install non-software groups as few as possible
# acct-group/netdev
# acct-group/android

# I think using realtime feature in Linux is not good, and, as a background component, it seems rtkit should not depend on polkit
sys-auth/rtkit
acct-user/rtkit
acct-group/rtkit

# we don't use X anymore
#x11-base/xorg-server
#x11-libs/libX11
#x11-libs/libxcb

# snort is old, and it manipulates /usr/src, use net-analyzer/suricata instead
net-analyzer/snort

# of course we should not use rpm
app-arch/rpm
"""

    _maskDeprecatedFileContent = """
# deprecated gnome libs
# gnome-base/gconf			# dirt-rally needs it

# app-misc/profiled & app-misc/mplugd replaces them all, in doubt
sys-power/acpid
sys-power/cpufreqd
sys-power/cpufrequtils
sys-power/ncpufreqd

# xorg is replaced by wayland
#x11-base/xorg-server
#x11-base/xorg-proto
#x11-libs/libX11

# don't redirect alsa to sound servers, so that overall architecture can be simpler
# media-plugins/alsa-plugins

# it depends on libsdl2[X]
games-fps/xonotic
"""


DEV_MIN_SIZE_IN_GB = 10                     # 10Gib

DEV_MIN_SIZE = 10 * 1024 * 1024 * 1024      # 10GiB
