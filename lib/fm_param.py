#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os


class FmConst:

    programName = "fpemud-os-sysman"

    libDir = os.path.join("/usr/lib64", programName)
    libexecDir = os.path.join("/usr/libexec", programName)
    dataDir = os.path.join("/usr/share", programName)

    portageCfgDir = "/etc/portage"
    portageDataDir = "/var/lib/portage"
    portageCacheDir = "/var/cache/portage"
    portageDbDir = "/var/db/pkg"

    portageMirrorsFile = os.path.join(portageCfgDir, "mirrors")
    portageCfgMakeProfile = os.path.join(portageCfgDir, "make.profile")
    portageCfgMakeConf = os.path.join(portageCfgDir, "make.conf")
    portageCfgReposDir = os.path.join(portageCfgDir, "repos.conf")
    portageCfgMaskDir = os.path.join(portageCfgDir, "package.mask")
    portageCfgUnmaskDir = os.path.join(portageCfgDir, "package.unmask")
    portageCfgUseDir = os.path.join(portageCfgDir, "package.use")
    portageCfgEnvDir = os.path.join(portageCfgDir, "package.env")
    portageCfgLicFile = os.path.join(portageCfgDir, "package.license")
    portageCfgAcceptKeywordsDir = os.path.join(portageCfgDir, "package.accept_keywords")
    portageCfgEnvDataDir = os.path.join(portageCfgDir, "env")
    portageCfgRepoPostsyncDir = os.path.join(portageCfgDir, "repo.postsync.d")

    configArchiveDir = os.path.join(portageDataDir, "config-archive")
    worldFile = os.path.join(portageDataDir, "world")

    patchesForGentooDir = os.path.join(portageCacheDir, "patches-for-gentoo")
    cloudOverlayDbDir = os.path.join(portageCacheDir, "overlay-db")
    laymanfilesDir = os.path.join(portageCacheDir, "laymanfiles")
    distDir = os.path.join(portageCacheDir, "distfiles")
    gentooLinuxCacheDir = os.path.join(portageCacheDir, "gentoo-linux")
    gentooRelengCacheDir = os.path.join(portageCacheDir, "gentoo-releng")
    mswinCacheDir = os.path.join(portageCacheDir, "mswin")

    stage4CacheDir = os.path.join(portageCacheDir, "stage4")
    stage4AssistOsAmd64CacheDir = os.path.join(stage4CacheDir, "assist_os-amd64")
    stage4AssistOsArm64CacheDir = os.path.join(stage4CacheDir, "assist_os-arm64")
    stage4GentooAmd64CacheDir = os.path.join(stage4CacheDir, "stage4-gentoo-amd64")
    stage4GentooArm64CacheDir = os.path.join(stage4CacheDir, "stage4-gentoo-arm64")
    stage4WinXpCacheDir = os.path.join(stage4CacheDir, "stage4-mswin_xp")
    stage4Win7CacheDir = os.path.join(stage4CacheDir, "stage4-mswin_7")

    bbkiCfgDir = "/etc/bbki"
    bbkiKernelFile = os.path.join(bbkiCfgDir, "bbki.kernel")
    bbkiKernelAddonDir = os.path.join(bbkiCfgDir, "bbki.kernel_addon")
    bbkiOptionsFile = os.path.join(bbkiCfgDir, "bbki.options")

    ccacheDir = "/var/cache/ccache"

    cfgDispatchConf = "/etc/dispatch-conf.conf"
    machineInfoFile = "/etc/machine-info"

    userUsrmanCfgDir = ".config/usrman"     # FIXME: decouple with usrman?
    userUsrmanCacheDir = ".cache/usrman"    # FIXME: decouple with usrman?
    userDefaultPassword = "123456"

    assistDiskName = "Fpemud OS Assistant Disk"
    assistDiskLabel = "ASSIST"

    supportOsProber = True

    buildServerDefaultPort = 2108
    buildServerConfFile = os.path.join(portageCfgDir, "build-server.conf")
    myCertFile = os.path.join(portageCfgDir, "cert.pem")
    myPrivKeyFile = os.path.join(portageCfgDir, "privkey.pem")


class FmParam:

    def __init__(self):
        super().__init__()

        self.singletonFile = "/run/sysman"
        self.tmpDir = "/tmp/sysman"
        self.tmpDirOnHdd = "/var" + self.tmpDir

        self.runMode = None             # "normal" | "prepare" | "setup"

        # business objects
        self.infoPrinter = None
        self.pkgManager = None
        self.swapManager = None
        self.logManager = None
        self.rescueManager = None
        self.otherHostManager = None
        self.userManager = None
        self.sysChecker = None
        self.sysUpdater = None
        self.sysCleaner = None

        self.basicCheck = None
