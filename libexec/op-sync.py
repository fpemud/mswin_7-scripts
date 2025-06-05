#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import sys
sys.path.append('/usr/lib64/fpemud-os-sysman')
from helper_pkg_warehouse import PkgWarehouse
from helper_pkg_warehouse import EbuildRepositories
from helper_pkg_warehouse import EbuildOverlays

runMode = sys.argv[1]
item = sys.argv[2]

if item == "sync":
    p = InfoPrinter(indent=int(sys.argv[3]))
    bSync = (sys.argv[4] == "1")
    spec = json.loads(sys.argv[5])

    # sync BBKI information
    if bSync:
        p.printInfo(">> Synchronizing BBKI information...")
        with bbkiObj.getKernelInstaller(spec) as kernelInstaller:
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
        if tlist != []:
            p.printInfo(">> Enabling packages in overlay \"%s\"..." % repo)
            for pkg in packageList:
                print("        - \"%s\"..." % (pkg))
                layman.enableOverlayPackage(repo, pkg, quiet=True)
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

    sys.exit(0)

if item == "sync-repo":
    repoName = sys.argv[3]
    repoman = EbuildRepositories()
    repoman.syncRepository(repoName)
    sys.exit(0)

if item == "sync-overlay":
    overlayName = sys.argv[3]
    EbuildOverlays().syncOverlay(overlayName)
    sys.exit(0)

if item == "add-trusted-overlay":
    overlayName = sys.argv[3]
    overlayVcsType = sys.argv[4]
    overlayUrl = sys.argv[5]
    EbuildOverlays().addTrustedOverlay(overlayName, overlayVcsType, overlayUrl)
    sys.exit(0)

if item == "add-transient-overlay":
    overlayName = sys.argv[3]
    overlayVcsType = sys.argv[4]
    overlayUrl = sys.argv[5]
    EbuildOverlays().addTransientOverlay(overlayName, overlayVcsType, overlayUrl)
    sys.exit(0)

if item == "enable-overlay-package":
    overlayName = sys.argv[3]
    packageList = sys.argv[4:]
    layman = EbuildOverlays()
    for pkg in packageList:
        print("        - \"%s\"..." % (pkg))
        layman.enableOverlayPackage(overlayName, pkg, quiet=True)
    sys.exit(0)

if item == "refresh-package-related-stuff":
    pkgwh = PkgWarehouse()
    pkgwh.refreshTargetUseFlags()
    sys.exit(0)

if item == "touch-portage-tree":
    PkgWarehouse().touchPortageTree()
    sys.exit(0)

assert False
