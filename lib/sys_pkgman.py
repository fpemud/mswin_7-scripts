#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import sys
from fm_util import FmUtil
from client_build_server import BuildServerSelector
from helper_dyncfg import DynCfgModifier
from helper_pkg_warehouse import EbuildOverlays
from helper_pkg_warehouse import CloudOverlayDb


class FmPkgMan:

    def __init__(self, param):
        self.param = param
        self.infoPrinter = self.param.infoPrinter

    def installPackage(self, pkgName, bTest, overlayName, overlayVcsType, overlayUrl):
        assert (overlayVcsType is None and overlayUrl is None) or (overlayName is not None and overlayVcsType is not None and overlayUrl is not None)

        # modify dynamic config
        self.infoPrinter.printInfo(">> Preparing...")
        layman = None
        if True:
            self.param.basicCheck()
            DynCfgModifier.update()
            layman = EbuildOverlays()
            print("")

        # add overlay
        if overlayName is not None and not layman.isOverlayExist(overlayName):
            # update overlay database
            self.infoPrinter.printInfo(">> Updating overlay database...")
            cloudDb = CloudOverlayDb()
            cloudDb.update()
            print("")

            # add overlay
            if overlayVcsType is None:
                if not cloudDb.hasOverlay(overlayName):
                    print("Overlay \"%s\" is not in overlay database, --vcs-type and --url must be specified." % (overlayName), file=sys.stderr)
                    return 1
                overlayVcsType, url = cloudDb.getOverlayVcsTypeAndUrl(overlayName)
                self.infoPrinter.printInfo(">> Adding %s overlay \"%s\" from \"%s\"..." % (overlayVcsType, overlayName, overlayUrl))
            else:
                self.infoPrinter.printInfo(">> Adding overlay...")
            layman.addTransientOverlay(overlayName, overlayVcsType, url)
            print("")

        # enable overlay package
        # FIXME: should guess package full name, should enable deps
        if overlayName is not None and layman.getOverlayType(overlayName) == "transient":
            self.infoPrinter.printInfo(">> Enable package \"%s\" in overlay \"%s\"..." % (pkgName, overlayName))
            layman.enableOverlayPackage(overlayName, pkgName)
            print("")

        # get build server
        if BuildServerSelector.hasBuildServerCfgFile():
            self.infoPrinter.printInfo(">> Selecting build server...")
            buildServer = BuildServerSelector.selectBuildServer()
            print("")
        else:
            buildServer = None

        # sync up files to server
        if buildServer is not None:
            self.infoPrinter.printInfo(">> Synchronizing up...")
            buildServer.syncUp()
            buildServer.startWorking()
            print("")

        # emerge package
        self.infoPrinter.printInfo(">> Installing %s..." % (pkgName))
        cmd = "/usr/libexec/fpemud-os-sysman/op-emerge-package.py"
        tmpOp = "1" if bTest else "0"
        if buildServer is not None:
            try:
                buildServer.sshExec(cmd, pkgName, tmpOp)
            finally:
                self.infoPrinter.printInfo(">> Synchronizing down system files...")
                buildServer.syncDownSystem()
                print("")
        else:
            FmUtil.cmdExec(cmd, pkgName, tmpOp)

        # end remote build
        if buildServer is not None:
            buildServer.dispose()
