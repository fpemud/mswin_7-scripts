#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import gstage4
import multiprocessing
from fm_util import Util
from fm_util import CloudCacheGentoo
from fm_util import CcacheLocalService
from fm_util import PrintLoadAvgThread
from fm_param import FmConst


class Stage4GentooBuilder:

    def __init__(self, infoPrinter, cloudOverlayDb, machine):
        self._stage4Info = {
            "amd64": {
                "subarch": "amd64",
                "variant": "systemd",
                "profile": "default/linux/amd64/23.0",
                "stage3-file": None,
            },
            "arm64": {
                "subarch": "arm64",
                "variant": "systemd",
                "profile": None,
                "stage3-file": None,
            },
        }
        self._p = infoPrinter
        self._cloudOverlayDb = cloudOverlayDb
        self._machine = machine
        self._snapshotFile = None

    def downloadFiles(self, bTitle):
        if bTitle:
            self._p.printInfo("- Downloading %s files..." % (Util.getOsName("gentoo")))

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
        ftPamSuWheelOk = gstage4.target_features.PamSuWheelOk()
        ftFpemudOs = TargetFeatureFpemudOs()

        # step
        self._p.printInfo("- Initializing...")
        c = CcacheLocalService()
        wdir = gstage4.WorkDir(workDir, reset=True)
        builder = None
        if True:
            s = gstage4.Settings()
            s.program_name = FmConst.programName
            s.log_dir = None
            s.verbose_level = 2
            s.host_cpu_core_count = multiprocessing.cpu_count()
            s.host_memory_size = Util.getPhysicalMemorySize() * 1024 * 1024 * 1024
            s.host_cooling_level = 10 if Util.hwcfgGetFanComponent(self._machine) is not None else 1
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
                gstage4.repositories.UserDefinedOverlay("fpemud-overlay", "git", "https://gitee.com/fpemud/gentoo-overlay"),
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

            builder.action_update_world(worldSet)

        # step: this step does nothing
        builder.action_install_kernel()

        # step
        self._p.printInfo("- Enabling services...")
        if True:
            serviceList = []
            builder.action_enable_services(service_list=serviceList)

        # step
        self._p.printInfo("- Initializing Fpemud OS...")
        builder.add_and_run_custom_action("set_root_password", gstage4.custom_actions.SetRootPassword("123456"))
        builder.add_and_run_custom_action("pam_su_wheel_ok", ftPamSuWheelOk.get_custom_action())
        builder.add_and_run_custom_action("init_fpemud_os", ftFpemudOs.get_custom_action_init_fpemud_os())
        builder.add_and_run_custom_action("robustify_by_barkspider", ftFpemudOs.get_custom_action_robustify_by_barkspider())

        # step
        self._p.printInfo("- Installing extra packages...")
        if True:
            worldSet = set()
            serviceList = []
            if True:
                ftSshServer.update_world_set(worldSet)
                ftSshServer.update_service_list(serviceList)
            if True:
                ftChrony.update_world_set(worldSet)
                ftChrony.update_service_list(serviceList)
            if True:
                ftNetworkManager.update_world_set(worldSet)
                ftNetworkManager.update_service_list(serviceList)
            if True:
                ftFpemudOs.update_world_set(worldSet)
                ftFpemudOs.update_service_list(serviceList)
            builder.add_and_run_custom_action("install_extra_packages", ftFpemudOs.get_custom_action_install_extra_packages(worldSet, serviceList))

        # step
        self._p.printInfo("- Cleaning up...")
        builder.add_and_run_custom_action("revert_etc_dir", ftFpemudOs.get_custom_action_revert_etc_dir())
        builder.action_cleanup()

        # finish
        builder.finish()

        return wdir


class TargetFeatureFpemudOs:

    @staticmethod
    def getSupportedSessionTypes():
        return [
            ("physical", "gui", "workstation"),
        ]

    def update_target_settings(self, target_settings):
        assert "80-fpemud-os" not in target_settings.pkg_use_files
        assert "80-fpemud-os" not in target_settings.pkg_mask_files
        assert "80-fpemud-os-sessions" not in target_settings.pkg_use_files

        target_settings.pkg_use_files["80-fpemud-os"] = self._useFileContent.strip("\n") + "\n"

        buf = ""
        buf += self._maskFileContent.strip("\n") + "\n"
        buf += "\n"
        buf += self._maskDeprecatedFileContent.strip("\n") + "\n"
        target_settings.pkg_mask_files["80-fpemud-os"] = buf

        buf = "app-admin/fpemud-os-gentoo-scripts"
        for access, ui, business in self.getSupportedSessionTypes():
            buf += " session-%s-%s-%s" % (access, ui, business)
        buf += "\n"
        target_settings.pkg_use_files["80-fpemud-os-sessions"] = buf

    def update_world_set(self, world_set):
        for access, ui, business in self.getSupportedSessionTypes():
            if access == "physical" and ui == "gui" and business == "workstation":
                world_set.add("x11-terms/kitty")
                world_set.add("media-fonts/noto")
                world_set.add("www-client/chromium")
                world_set.add("app-office/libreoffice")
                world_set.add("dev-util/meld")
                world_set.add("app-editors/vscode")
                world_set.add("media-gfx/gimp")

    def update_service_list(self, service_list):
        for access, ui, business in self.getSupportedSessionTypes():
            if access == "physical" and ui == "gui" and business == "workstation":
                if "greetd" not in service_list:
                    service_list.append("greetd")

    def get_custom_action_init_fpemud_os(self):
        custom_script_list = []

        pkgList = [
            "app-admin/fpemud-os-gentoo-scripts",
            "app-admin/fpemud-os-usrman",
            "app-admin/fpemud-os-in-focus-db",
        ]
        custom_script_list.append(gstage4.scripts.OneLinerScript("emerge %s" % (" ".join(pkgList))))

        custom_script_list.append(gstage4.scripts.OneLinerScript("mv /etc/mrget /etc/mrget.bak"))

        s = gstage4.scripts.PlacingFilesScript()
        if os.path.exists("/etc/machine-info"):
            s.append_host_file("/etc/machine-info")
        if os.path.exists("/etc/machine-hwcfg"):
            s.append_host_file("/etc/machine-hwcfg")
        s.append_host_dir("/etc/mrget")
        custom_script_list.append(s)

        # basic setup
        custom_script_list.append(gstage4.scripts.OneLinerScript("FPEMUD_OS_PREPARE=1 sysman init"))
        custom_script_list.append(gstage4.scripts.OneLinerScript("FPEMUD_OS_PREPARE=1 sysman update"))

        return gstage4.custom_actions.SimpleCustomAction(*custom_script_list)

    def get_custom_action_robustify_by_barkspider(self):
        custom_script_list = []

        custom_script_list.append(gstage4.scripts.OneLinerScript("emerge barkspider"))

        # re-install packages so that they can be robustified
        custom_script_list.append(gstage4.scripts.OneLinerScript("emerge -1 net-misc/wget"))

        # change configure so that the applications can be robustified
        custom_script_list.append(gstage4.scripts.OneLinerScript("barkspider robustify all"))

        return gstage4.custom_actions.SimpleCustomAction(*custom_script_list)

    def get_custom_action_install_extra_packages(self, packageSet, serviceList):
        custom_script_list = []
        for p in packageSet:
            custom_script_list.append(gstage4.scripts.OneLinerScript("FPEMUD_OS_PREPARE=1 sysman install-package %s" % (p)))
        for s in serviceList:
            custom_script_list.append(gstage4.scripts.OneLinerScript("systemctl enable %s -q" % (s)))
        return gstage4.custom_actions.SimpleCustomAction(*custom_script_list)

    def get_custom_action_revert_etc_dir(self):
        custom_script_list = [
            gstage4.scripts.OneLinerScript("rm -f /etc/machine-info"),
            gstage4.scripts.OneLinerScript("rm -f /etc/machine-hwcfg"),
            gstage4.scripts.OneLinerScript("rm -rf /etc/mrget ; mv /etc/mrget.bak /etc/mrget"),
        ]
        return gstage4.custom_actions.SimpleCustomAction(*custom_script_list)

    _useFileContent = """
# don't build service files by default (needs gstage4.AddSystemServiceUseFlag)
*/*                                                                                                        -system-service

# no lvm
sys-boot/grub                                                                                              -device-mapper

# lzo and lz4 is mutile exclusive for openvpn
net-vpn/openvpn                                                                                            -lz4

# don't use gentoo branding
*/*                                                                                                        -branding

# eliminate /etc/local.d and some other Gentoo features
sys-apps/systemd                                                                                           vanilla

# eliminate /usr/bin/poweroff and friends
sys-apps/systemd                                                                                           -sysv-utils

# we start fcitx using usrman-session
app-i18n/fcitx                                                                                             -autostart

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

# we use sys-fs/fusefat from your-own-os overlay
sys-fs/libfat

# we use net-p2p/monero-gui::booboo, that package integrates better with the whole system
net-p2p/monero-gui-bin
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
