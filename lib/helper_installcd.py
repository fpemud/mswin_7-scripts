#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import io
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


class Stage4Gentoo:

    def __init__(self, infoPrinter, cloudOverlayDb, machine):
        self._stage4Info = {
            "amd64": {
                "subarch": "amd64",
                "variant": "systemd",
                "profile": "default/linux/amd64/23.0",
                "stage3-file": None,
                "work-dir": None
            },
            "arm64": {
                "subarch": "arm64",
                "variant": "systemd",
                "profile": None,
                "stage3-file": None,
                "work-dir": None
            },
        }
        self._p = infoPrinter
        self._cloudOverlayDb = cloudOverlayDb
        self._machine = machine
        self._snapshotFile = None

    def downloadFiles(self):
        self._p.printInfo("- Downloading Gentoo Linux files...")
        cache = CloudCacheGentoo(FmConst.gentooLinuxCacheDir)
        cache.sync()
        for arch, v in self._stage4Info.items():
            assert arch in cache.get_arch_list()
            assert v["subarch"] in cache.get_subarch_list(arch)
        for arch, v in self._stage4Info.items():
            try:
                v["stage3-file"] = cache.get_latest_stage3(arch, v["subarch"], v["variant"], cached_only=True)   # prefer local stage3 file
            except FileNotFoundError:
                v["stage3-file"] = cache.get_latest_stage3(arch, v["subarch"], v["variant"])
        self._snapshotFile = cache.get_latest_snapshot()                                                         # always use newest snapshot

    def build(self, arch, workDir):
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
        self._p.printInfo("- Initializing...")
        c = CcacheLocalService()
        wdir = gstage4.WorkDir(workDir)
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
            ts.profile = self._stage4Info[arch]["profile"]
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

            builder = gstage4.Builder(s, ts, wdir)
            ftKernel.remove_actions(builder)

        # step
        self._p.printInfo("- Extracting seed stage...")
        with gstage4.seed_stages.GentooStage3Archive(*self._stage4Info[arch]["stage3-file"]) as ss:
            builder.action_unpack(ss)

        # step
        self._p.printInfo("- Installing gentoo repository...")
        gentooRepo = gstage4.repositories.GentooSnapshot(self._snapshotFile)
        builder.action_create_gentoo_repository(gentooRepo)

        # step
        self._p.printInfo("- Generating configurations...")
        if True:
            builder.action_init_confdir()

        # step
        self._p.printInfo("- Installing overlays...")
        if True:
            builder.action_create_overlays([
                gstage4.repositories.UserDefinedOverlay("guru", *self._cloudOverlayDb.getOverlayVcsTypeAndUrl("guru")),
                gstage4.repositories.UserDefinedOverlay("mirrorshq-overlay", "git", "https://gitee.com/mirrorshq/gentoo-overlay"),
                gstage4.repositories.UserDefinedOverlay("your-own-os-overlay", "git", "https://gitee.com/your-own-os/gentoo-overlay"),
                gstage4.repositories.UserDefinedOverlay("fpemud-overlay", "git", "https://gitee.com/fpemud/fpemud-overlay"),
            ])

        # step
        with PrintLoadAvgThread(self._p.getIndentStr() + "- Updating world..."):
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

            builder.action_update_world(worldSet)

        # step
        self._p.printInfo("- Enabling services...")
        if True:
            serviceList = []
            ftSshServer.update_service_list(serviceList)
            ftChrony.update_service_list(serviceList)
            ftNetworkManager.update_service_list(serviceList)
            builder.action_enable_services(service_list=serviceList)

        # step
        self._p.printInfo("- Customizing...")
        builder.add_and_run_custom_action("set_root_password", gstage4.custom_actions.SetRootPassword("123456"))
        builder.add_and_run_custom_action("init_fpemud_os", ftFpemudOs.get_custom_action_init_fpemud_os())

        # step
        self._p.printInfo("- Cleaning up...")
        builder.action_cleanup()

        # finish
        builder.finish()
        self._stage4Info[arch]["work-dir"] = wdir

    def getWorkDir(self, arch):
        assert self._stage4Info[arch]["work-dir"] is not None
        return self._stage4Info[arch]["work-dir"]

    def isCompleted(self, arch):
        return self._stage4Info[arch]["work-dir"] is not None


class Stage4WinXp:

    def __init__(self, infoPrinter, tmpDir):
        self._stage4Info = {
            "product-id": "windows-xp-professional.x86.en-US",
            "iso": os.path.join(tmpDir, "windows-xp-professional.x86.en-us.iso"),
            "work-dir": None,
        }
        self._p = infoPrinter

    def downloadFiles(self):
        self._p.printInfo("- Downloading Microsoft Windows XP files...")
        # os.makedirs(FmConst.mswinCacheDir, exist_ok=True)
        # for arch, v in self._stage4Info["windows-xp"].items():
        #     self._winCache.download(v["product-id"], FmConst.mswinCacheDir, create_product_subdir=True)

    def build(self, workDir):
        # step
        self._p.printInfo("        - Initializing...")
        wdir = wstage4.WorkDir(workDir)
        wdir.initialize()

        s = wstage4.Settings()
        s.program_name = FmConst.programName
        s.verbose_level = 0

        ts = wstage4.os_winxp.TargetSettings()
        ts.arch = wstage4.Arch.X86
        ts.version = wstage4.Version.WINDOWS_XP
        ts.edition = wstage4.Edition.WINDOWS_XP_PROFESSIONAL
        ts.lang = wstage4.Lang.en_US

        builder = wstage4.Builder(s, ts, wdir)
        builder.action_prepare(wstage4.os_winxp.LocalWindowsInstallIsoFile(ts.arch, ts.version, ts.edition, ts.lang, self._stage4Info["iso"]))

        # step
        self._p.printInfo("        - Installing windows...")
        builder.action_install_os()

        # step
        self._p.printInfo("        - Installing core applications...")
        builder.action_install_core_applications()

        # step
        self._p.printInfo("        - Installing extra applications...")
        builder.action_install_extra_applications()

        # step
        self._p.printInfo("        - Customizing...")
        builder.action_customize_system()

        # step
        self._p.printInfo("        - Cleaning up...")
        builder.action_cleanup()

        self._stage4Info["work-dir"] = wdir

    def getWorkDir(self):
        assert self._stage4Info["work-dir"] is not None
        return self._stage4Info["work-dir"]

    def isCompleted(self):
        return self._stage4Info["work-dir"] is not None


class Stage4Win7:

    def __init__(self, infoPrinter, tmpDir):
        self._stage4Info = {
            "amd64": {
                "product-id": "windows-7-ultimate.x86_64.en-us",
                "iso": os.path.join(tmpDir, "windows-7-ultimate.x86_64.en-US.iso"),
                "work-dir": None,
            },
        }
        self._p = infoPrinter

    def downloadFiles(self):
        self._p.printInfo("- Downloading Microsoft Windows 7 files...")
        # os.makedirs(FmConst.mswinCacheDir, exist_ok=True)
        # for arch, v in self._stage4Info["windows-7"].items():
        #     self._winCache.download(v["product-id"], FmConst.mswinCacheDir, create_product_subdir=True)

    def build(self, workDir):
        # step
        self._p.printInfo("- Initializing...")
        wdir = wstage4.WorkDir(workDir)
        wdir.initialize()

        s = wstage4.Settings()
        s.program_name = FmConst.programName
        s.verbose_level = 0

        ts = wstage4.os_win7.TargetSettings()
        ts.arch = wstage4.Arch.X86_64
        ts.version = wstage4.Version.WINDOWS_7
        ts.edition = wstage4.Edition.WINDOWS_7_ULTIMATE
        ts.lang = wstage4.Lang.en_US

        builder = wstage4.Builder(s, ts, wdir)
        builder.action_prepare(wstage4.os_win7.LocalWindowsInstallIsoFile(ts.arch, ts.version, ts.edition, ts.lang, self._stage4Info["iso"]))

        # step
        self._p.printInfo("- Installing windows...")
        builder.action_install_os()

        # step
        self._p.printInfo("- Installing core applications...")
        builder.action_install_core_applications()

        # step
        self._p.printInfo("- Installing extra applications...")
        builder.action_install_extra_applications()

        # step
        self._p.printInfo("- Customizing...")
        builder.action_customize_system()

        # step
        self._p.printInfo("- Cleaning up...")
        builder.action_cleanup()

        self._stage4Info["work-dir"] = wdir

    def getWorkDir(self):
        assert self._stage4Info["work-dir"] is not None
        return self._stage4Info["work-dir"]

    def isCompleted(self):
        return self._stage4Info["work-dir"] is not None


class Stage4LineageOs:
    pass


class AssistOs:

    def __init__(self, infoPrinter, machine, bHasMemTest):
        self._targetSystemInfo = {
            "amd64": {
                "subarch": "amd64",
                "variant": "openrc",
                "stage3-file": None,
                "releng-spec": None,
                "work-dir": None,
            },
            # "arm64": {
            #     "subarch": "arm64",
            #     "completed": False
            # },
        }
        self._p = infoPrinter
        self._machine = machine
        self._bHasMemTest = bHasMemTest
        self._snapshotFile = None

    def getArchList(self):
        return self._targetSystemInfo.keys()

    def downloadFiles(self):
        self._p.printInfo("- Downloading Assist OS (which is also Gentoo Linux) files...")

        cache = CloudCacheGentoo(FmConst.gentooLinuxCacheDir)
        cache.sync()
        for arch, v in self._targetSystemInfo.items():
            assert arch in cache.get_arch_list()
            assert v["subarch"] in cache.get_subarch_list(arch)
        for arch, v in self._targetSystemInfo.items():
            try:
                v["stage3-file"] = cache.get_latest_stage3(arch, v["subarch"], v["variant"], cached_only=True)   # prefer local stage3 file
            except FileNotFoundError:
                v["stage3-file"] = cache.get_latest_stage3(arch, v["subarch"], v["variant"])
        self._snapshotFile = cache.get_latest_snapshot()                                                         # always use newest snapshot

        cache = CloudCacheGentooReleng(FmConst.gentooRelengCacheDir)
        cache.sync()
        for arch, v in self._targetSystemInfo.items():
            v["releng-spec"] = cache.get_spec(arch, v["subarch"], "installcd-stage2-minimal")
            if arch == "amd64":
                # FIXME: "default/linux/amd64/17.1/no-multilib" update world error, sucks, change it to "default/linux/amd64/23.0/no-multilib"
                v["releng-spec"].profile = v["releng-spec"].profile.replace("/17.1/", "/23.0/")

    def build(self, arch, workDir):
        ftFixbug = gstage4.target_features.FixBugs()
        ftKernel = gstage4.target_features.UseGenkernel(kernel_sources_pkg_atom=self._targetSystemInfo[arch]["releng-spec"].kernel_sources_pkg_atom,
                                                        kernel_config=self._targetSystemInfo[arch]["releng-spec"].kernel_config,
                                                        check_kernel_config_version=True)
        ftPackageManager = gstage4.target_features.UsePortage()
        ftServiceManager = gstage4.target_features.UseOpenrc()
        ftNoDeprecate = gstage4.target_features.NotUseDeprecatedPackagesAndFunctions()
        ftPreferGnu = gstage4.target_features.PreferGnuAndGpl()
        ftPreferBinPkg = gstage4.target_features.PreferBinaryPackage()
        ftPreferSystemComponent = gstage4.target_features.PreferSystemComponent()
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
        ftMemTest = gstage4.target_features.MemTest()
        # ftGettyAutoLogin = gstage4.target_features.GettyAutoLogin()

        # step
        self._p.printInfo("        - Initializing...")
        c = CcacheLocalService()
        wdir = gstage4.WorkDir(workDir)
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
            ftFixbug.update_target_settings(ts)
            ftKernel.update_target_settings(ts)
            ftPackageManager.update_target_settings(ts)
            ftServiceManager.update_target_settings(ts)
            ftNoDeprecate.update_target_settings(ts)
            ftPreferGnu.update_target_settings(ts)
            ftPreferBinPkg.update_target_settings(ts)
            ftPreferSystemComponent.update_target_settings(ts)
            ftChrony.update_target_settings(ts)
            ftNetworkManager.update_target_settings(ts)
            ftTailorGit.update_target_settings(ts)
            ftTailorWget.update_target_settings(ts)
            ftTailorRsync.update_target_settings(ts)
            if self._bHasMemTest:
                ftMemTest.update_target_settings(ts)
            if c.is_enabled():
                # we use ccache if host uses ccache
                ts.build_opts.ccache = True

            builder = gstage4.Builder(s, ts, wdir)

        # step
        self._p.printInfo("- Extracting seed stage...")
        with gstage4.seed_stages.GentooStage3Archive(*self._targetSystemInfo[arch]["stage3-file"]) as ss:
            builder.action_unpack(ss)

        # step
        self._p.printInfo("- Installing gentoo repository...")
        gentooRepo = gstage4.repositories.GentooSnapshot(self._snapshotFile)
        builder.action_create_gentoo_repository(gentooRepo)

        # step
        self._p.printInfo("- Generating configurations...")
        if True:
            builder.action_init_confdir()

        # step
        self._p.printInfo("- Installing overlays...")
        builder.action_create_overlays([
            gstage4.repositories.UserDefinedOverlay("mirrorshq-overlay", "git", "https://gitee.com/mirrorshq/gentoo-overlay"),
            gstage4.repositories.UserDefinedOverlay("your-own-os-overlay", "git", "https://gitee.com/your-own-os/gentoo-overlay"),
            gstage4.repositories.UserDefinedOverlay("fpemud-overlay", "git", "https://gitee.com/fpemud/fpemud-overlay"),                         # app-admin/fpemud-os-installcd-meta
        ])

        # step
        with PrintLoadAvgThread(self._p.getIndentStr() + "- Updating world..."):
            worldSet = {
                "app-admin/eselect",
                "app-admin/fpemud-os-installcd-meta",           # FIXME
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
                "app-text/tree",
                "dev-lang/python",
                "dev-util/strace",
                "dev-vcs/git",
                "dev-vcs/subversion",
                "net-misc/rsync",
                "net-misc/wget",
                "sys-apps/dmidecode",
                "sys-apps/lm-sensors",
                "sys-apps/lshw",
                "sys-apps/smartmontools",
                "sys-boot/grub",
                "sys-apps/file",
                "sys-apps/hdparm",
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
                "sys-process/bpytop",
                "sys-process/lsof",
                "sys-process/iotop",
            }
            if self._bHasMemTest:
                ftMemTest.update_world_set(worldSet)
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
        with PrintLoadAvgThread(self._p.getIndentStr() + "- Building kernel..."):
            builder.action_install_kernel()

        # step
        self._p.printInfo("- Enabling services...")
        if True:
            serviceList = []
            ftSshServer.update_service_list(serviceList)
            ftChrony.update_service_list(serviceList)
            ftNetworkManager.update_service_list(serviceList)
            builder.action_enable_services(serviceList)

        # step
        self._p.printInfo("- Customizing...")
        if True:
            # builder.add_and_run_custom_action("auto_login", ftGettyAutoLogin.get_custom_action())
            builder.add_and_run_custom_action("set_root_password", gstage4.custom_actions.SetRootPassword("123456"))
            builder.add_and_run_custom_action("remove_usr_src_dir_content", gstage4.custom_actions.RemoveUsrSrcDirectoryContent())

        # step
        self._p.printInfo("- Cleaning up...")
        builder.action_cleanup()

        # finish
        builder.finish()
        self._targetSystemInfop[arch]["work-dir"] = wdir

    def getWorkDir(self, arch):
        assert self._targetSystemInfo[arch]["work-dir"] is not None
        return self._targetSystemInfo[arch]["work-dir"]

    def isCompleted(self, arch):
        return self._targetSystemInfo[arch]["work-dir"] is not None


class InstallCdBuilder:

    DEV_TYPE_ISO = "iso"
    DEV_TYPE_CDROM = "cdrom"
    DEV_TYPE_USB_STICK = "usb-stick"

    def __init__(self, infoPrinter, cloudOverlayDb, devType, tmpDir, machine, **kwargs):
        self._archDirDict = {
            "i386": "x86",
            "amd64": "x86_64",
            "arm64": "arm64",
        }
        self._archNameDict = {
            "i386": "X86",
            "amd64": "X86_64",
            "arm64": "ARM64",
        }

        self._stage4Gentoo = Stage4Gentoo(infoPrinter, cloudOverlayDb, machine)
        self._stage4WinXp = Stage4WinXp(infoPrinter, tmpDir)
        self._stage4Win7 = Stage4Win7(infoPrinter, tmpDir)
        self._targetSys = AssistOs(infoPrinter, machine)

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

        self._tmpDir = tmpDir

    def getDevType(self):
        return self._devType

    def getArchName(self, arch):
        return self._archNameDict[arch]

    def downloadFiles(self):
        self._stage4Gentoo.downloadFiles()
        self._stage4WinXp.downloadFiles()
        self._stage4Win7.downloadFiles()
        self._targetSys.downloadFiles()

    def buildGentooLinuxStage4(self, arch):
        self._stage4Gentoo.build(arch, os.path.join(self._tmpDir, "stage4-gentoo-%s" % (arch)))

    def buildWindowsXpStage4(self, arch):
        assert arch == "amd64"
        self._stage4WinXp.build(os.path.join(self._tmpDir, "stage4-winxp"))

    def buildWindows7Stage4(self, arch):
        assert arch == "amd64"
        self._stage4Win7.build(os.path.join(self._tmpDir, "stage4-win7"))

    def buildTargetSystem(self, arch):
        self._targetSys.build(arch, os.path.join(self._tmpDir, "instcd-rootfs-%s" % (arch)))

    def exportTargetSystem(self):
        assert any([self._targetSys.isCompleted(x) for x in self._targetSys.getArchList()])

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

            # copy Gentoo Linux stage4 files
            for arch in ["amd64", "arm64"]:
                if self._stage4Gentoo.isCompleted(arch):
                    srcDir = self._stage4Gentoo.getWorkDir(arch).path
                    dstFile = os.path.join(dataDir, "gentoo-linux-%s.tar.bz2" % (arch))
                    with tarfile.open(dstFile, mode="x:bz2") as tf:
                        tf.add(srcDir, arcname="/")

            # copy Windows XP stage4 files
            if self._stage4WinXp.isCompleted():
                FmUtil.compressBz2(self._stage4WinXp.getWorkDir().image_filepath,
                                   os.path.join(dataDir, "microsoft-windows-xp.image.bz2"))

            # copy Windows 7 stage4 files
            if self._stage4Win7.isCompleted():
                FmUtil.compressBz2(self._stage4Win7.getWorkDir().image_filepath,
                                   os.path.join(dataDir, "microsoft-windows-7.image.bz2"))

            # install target system files into usb stick
            for arch in self._targetSys.getArchList():
                if not self._targetSys.isCompleted(arch):
                    continue

                sp = self._targetSys.getWorkDir(arch).path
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


class NewHost:

    def __init__(self, targetOs, hostname, devOrIp, tmpDir, **kwargs):
        if targetOs == "gentoo":
            self._targetOs = Stage4Gentoo(kwargs["cloudOverlayDb"])
        elif targetOs == "mswin-xp":
            self._targetOs = Stage4WinXp(None)
        elif targetOs == "mswin-7":
            self._targetOs = Stage4Win7(None)
        elif targetOs == "mswin-10":
            assert False
        elif targetOs == "lineage-12":
            assert False
        else:
            assert False

        self._hostname = hostname
        self._devOrIp = devOrIp
        self._tmpDir = tmpDir

        self._arch = None

    def probeTarget(self):
        pass

    def downloadFiles(self):
        self._targetOs.downloadFiles(p)

    def build(self):
        workDir = os.path.join(self._tmpDir, "stage4")
        if isinstance(self._targetOs, Stage4Gentoo):
            self._targetOs.build(self._arch, workDir, p)
        elif isinstance(self._targetOs, Stage4WinXp):
            self._targetOs.build(workDir, p)
        elif isinstance(self._targetOs, Stage4Win7):
            self._targetOs.build(workDir, p)
        else:
            assert False

    def flush(self):
        if isinstance(self._targetOs, Stage4Gentoo):
            pass
        elif isinstance(self._targetOs, Stage4WinXp):
            pass
        elif isinstance(self._targetOs, Stage4Win7):
            pass
        else:
            assert False


class TargetFeatureFpemudOs:

    def update_target_settings(self, target_settings):
        assert "80-fpemud-os" not in target_settings.pkg_use_files
        assert "80-fpemud-os" not in target_settings.pkg_mask_files

        target_settings.pkg_use_files["80-fpemud-os"] = self._useFileContent.strip("\n") + "\n"

        buf = ""
        buf += self._maskFileContent.strip("\n") + "\n"
        buf += "\n"
        buf += self._maskDeprecatedFileContent.strip("\n") + "\n"
        target_settings.pkg_mask_files["80-fpemud-os"] = buf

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
