#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import wstage4
import wstage4.os_winxp
import wstage4.os_win7
from fm_param import FmConst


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

