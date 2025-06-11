#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import sys
import json
import bbki
# import elemlib
sys.path.append('/usr/lib64/fpemud-os-sysman')
from fm_util import Util
from fm_util import InfoPrinter
from helper_bbki import BbkiWrapper
from helper_pkg_warehouse import PkgWarehouse
from helper_pkg_warehouse import CloudOverlayDb


p = InfoPrinter(indent=int(sys.argv[1]))
bSync = Util.str01ToBool(sys.argv[2])
bootEntrySpec = bbki.BootEntrySpec(json.loads(sys.argv[3]))

# sync BBKI information
if bSync:
    p.printInfo(">> Synchronizing BBKI information...")
    bbkiObj = BbkiWrapper(None, bStrict=False)
    with bbkiObj.getKernelInstaller(bootEntrySpec) as kernelInstaller:
        kernelInstaller.sync()
    print("")

# update cloud overlay db
overlayDb = CloudOverlayDb()
if bSync or not overlayDb.isUpdateComplete():
    p.printInfo(">> Synchronizing cloud overlay database...")
    overlayDb.update()
    print("")

# sync repository directories
pkgwh = PkgWarehouse()
for repoName in pkgwh.repoman.getRepositoryList():
    if bSync or not pkgwh.repoman.isRepoExist(repoName):
        repoDir = pkgwh.repoman.getRepoDir(repoName)
        p.printInfo(">> Synchronizing repository \"%s\"..." % (repoName))
        pkgwh.repoman.syncRepository(repoName)
        print("")

# sync overlay directories
for overlayName in pkgwh.layman.getOverlayList():
    if pkgwh.layman.getOverlayType(overlayName) == "static":
        continue
    if bSync or not pkgwh.layman.isOverlayExist(overlayName):
        p.printInfo(">> Synchronizing overlay \"%s\"..." % (overlayName))
        pkgwh.layman.syncOverlay(overlayName)
        print("")

# add pre-enabled overlays
for repo, ourl in pkgwh.getPreEnableOverlays().items():
    if not pkgwh.layman.isOverlayExist(repo):
        p.printInfo(">> Installing overlay \"%s\"..." % repo)
        vcsType = "git"
        if overlayDb.hasOverlay(repo):
            vcsType, ourl = overlayDb.getOverlayVcsTypeAndUrl(repo)
        if ourl is None:
            raise Exception("no URL for overlay %s" % repo)
        pkgwh.layman.addTrustedOverlay(repo, vcsType, ourl)
        print("")

# add pre-enabled overlays by pre-enabled package
for repo, data in pkgwh.getPreEnablePackages().items():
    ourl = data[0]
    if not pkgwh.layman.isOverlayExist(repo):
        p.printInfo(">> Installing overlay \"%s\"..." % repo)
        vcsType = "git"
        if overlayDb.hasOverlay(repo):
            vcsType, ourl = overlayDb.getOverlayVcsTypeAndUrl(repo)
        if ourl is None:
            raise Exception("no URL for overlay %s" % repo)
        pkgwh.layman.addTransientOverlay(repo, vcsType, ourl)
        print("")

# add pre-enabled packages
for repo, data in pkgwh.getPreEnablePackages().items():
    tlist = [x for x in data[1] if not pkgwh.layman.isOverlayPackageEnabled(repo, x)]
    if len(tlist) > 0:
        p.printInfo(">> Enabling packages in overlay \"%s\"..." % repo)
        for pkg in tlist:
            print("        - \"%s\"..." % (pkg))
            pkgwh.layman.enableOverlayPackage(repo, pkg, quiet=True)
        print("")

# refresh package related stuff
pkgwh.refreshTargetUseFlags()

# eliminate "Performing Global Updates"
pkgwh.touchPortageTree()

# sync element storage
if bSync:
    p.printInfo(">> Synchronizing elements information...")
    # with elemlib.Library(elemlib.Library.PriviledgeLevel.SYSTEM) as locStor:
    #     for etype in locStor.all_etypes():
    #         print("        - Type: %s..." % (etype))
    #         locStor.sync(etype)
    print("")
