#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import wstage4
import wstage4.os_winxp
import wstage4.os_win7
from fm_util import FmUtil
from fm_param import FmConst


class Stage4WinXpBuilder:

    def __init__(self, infoPrinter, tmpDir):
        self._arch = wstage4.Arch.X86
        self._version = wstage4.Version.WINDOWS_XP
        self._edition = wstage4.Edition.WINDOWS_XP_PROFESSIONAL
        self._lang = wstage4.Lang.en_US
        self._isoFullfn = os.path.join(FmConst.mswinCacheDir, "windows-xp-professional.x86.en-us.iso")
        self._virtioIsoFulfn = os.path.join(FmConst.mswinCacheDir, "virtio.iso")
        self._p = infoPrinter

    def downloadFiles(self, bTitle):
        if bTitle:
            self._p.printInfo("- Downloading %s files..." % (FmUtil.getOsName("mswin-xp")))

        os.makedirs(FmConst.mswinCacheDir, exist_ok=True)
        self._installIsoFile = wstage4.os_winxp.CloudInstallationMedia(self._arch, self._version, self._edition, self._lang, False,
                                                                       local_iso_filepath=self._isoFullfn,
                                                                       local_virtio_win_iso_filepath=self._virtioIsoFulfn)
        self._installIsoFile.download()

    def build(self, workDir):
        # step
        self._p.printInfo("- Initializing...")
        wdir = wstage4.WorkDir(workDir, reset=True)
        builder = None
        if True:
            s = wstage4.Settings()
            s.program_name = FmConst.programName
            s.verbose_level = 0

            ts = wstage4.os_winxp.TargetSettings()
            ts.arch = self._arch
            ts.version = self._version
            ts.edition = self._edition
            ts.lang = self._lang
            ts.product_key = "HCQ9D-TVCWX-X9QRG-J4B2Y-GR2TT"            # FIXME
            ts.user_name = FmConst.mainUserName
            ts.timezone_index = "085"                                   # FIXME
            ts.keyboard_layout = "US"                                   # FIXME

            builder = wstage4.Builder(s, ts, wdir)
            builder.action_prepare(self._installIsoFile)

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

        # finish
        builder.finish()

        return wdir


class Stage4Win7Builder:

    def __init__(self, infoPrinter, tmpDir):
        self._stage4Info = {
            "product-id": "windows-7-ultimate.x86_64.en-us",
            "iso": os.path.join(tmpDir, "windows-7-ultimate.x86_64.en-US.iso"),
        }
        self._p = infoPrinter

    def downloadFiles(self, bTitle):
        if bTitle:
            self._p.printInfo("- Downloading %s files..." % (FmUtil.getOsName("mswin-7")))

        # os.makedirs(FmConst.mswinCacheDir, exist_ok=True)
        # for arch, v in self._stage4Info["windows-7"].items():
        #     self._winCache.download(v["product-id"], FmConst.mswinCacheDir, create_product_subdir=True)

    def build(self, workDir):
        # step
        self._p.printInfo("- Initializing...")
        wdir = wstage4.WorkDir(workDir, reset=True)
        builder = None
        if True:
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

        # finish
        builder.finish()

        return wdir
