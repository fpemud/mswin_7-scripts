#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import io
import shutil
import pycdlib
import gstage4
import gstage4.scripts
import gstage4.seed_stages
import gstage4.repositories
import gstage4.custom_actions
import gstage4.target_features
import strict_hdds
import grub_install
import multiprocessing
from fm_util import FmUtil
from fm_util import TmpMount
from fm_util import CloudCacheGentoo
from fm_util import CloudCacheGentooReleng
from fm_util import PrintLoadAvgThread
from fm_util import CcacheLocalService
from fm_param import FmConst


class RescueCdBuilder:

    DEV_TYPE_ISO = "iso"
    DEV_TYPE_CDROM = "cdrom"
    DEV_TYPE_USB_STICK = "usb-stick"
    DEV_TYPE_RESCUE_OS = "rescue-os"

    def __init__(self, devType, tmpDir, machine, **kwargs):
        self._tmpDir = tmpDir
        self._machine = machine

        self._archInfoDict = {
            "amd64": {
                "subarch": "amd64",
                "variant": "openrc",
                "dirname": "x86_64",
                "completed": False,
            },
            # "arm64": {
            #     "subarch": "arm64",
            #     "variant": None,
            #     "dirname": "arm64",
            #     "completed": False,
            # },
        }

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
        elif self._devType == self.DEV_TYPE_RESCUE_OS:
            self._storageLayout = kwargs["storage_layout"]      # FIXME: for detecting bios/efi
            self._rescueOsSpec = kwargs["rescue_os_spec"]
            assert len(kwargs) == 2                             # redundant kwargs should not exist
        else:
            assert False

        self._stage3FilesDict = dict()
        self._snapshotFile = None
        self._relengSpecDict = dict()

    def getDevType(self):
        return self._devType

    def getArchName(self, arch):
        return self._archInfoDict[arch]["dirname"]

    def downloadFiles(self):
        # sync
        cache = CloudCacheGentoo(FmConst.gentooLinuxCacheDir)
        cache.sync()
        cache2 = CloudCacheGentooReleng(FmConst.gentooRelengCacheDir)
        cache2.sync()

        # prefer local stage3 file
        for arch, v in self._archInfoDict.items():
            assert arch in cache.get_arch_list()
            assert v["subarch"] in cache.get_subarch_list(arch)
        for arch, v in self._archInfoDict.items():
            try:
                self._stage3FilesDict[arch] = cache.get_latest_stage3(arch, v["subarch"], v["variant"], cached_only=True)
            except FileNotFoundError:
                self._stage3FilesDict[arch] = cache.get_latest_stage3(arch, v["subarch"], v["variant"])

        # always use newest snapshot
        self._snapshotFile = cache.get_latest_snapshot()

        # get releng spec
        for arch, v in self._archInfoDict.items():
            self._relengSpecDict[arch] = cache2.get_spec(arch, v["subarch"], "installcd-stage2-minimal")
            if arch == "amd64":
                # "default/linux/amd64/17.1/no-multilib" update world error, sucks, change it to "default/linux/amd64/23.0/no-multilib"
                self._relengSpecDict[arch].profile = self._relengSpecDict[arch].profile.replace("/17.1/", "/23.0/")

    def buildTargetSystem(self, arch):
        ftFixbug = gstage4.target_features.FixBugs()
        ftKernel = gstage4.target_features.UseGenkernel(kernel_sources_pkg_atom=self._relengSpecDict[arch].kernel_sources_pkg_atom,
                                                        kernel_config=self._relengSpecDict[arch].kernel_config,
                                                        check_kernel_config_version=True)
        ftPackageManager = gstage4.target_features.UsePortage()
        ftServiceManager = gstage4.target_features.UseOpenrc()
        ftNoDeprecate = gstage4.target_features.NotUseDeprecatedPackagesAndFunctions()
        ftPerferGnu = gstage4.target_features.PreferGnuAndGpl()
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
        print("        - Initializing...")
        c = CcacheLocalService()
        builder = None
        if True:
            wdir = gstage4.WorkDir(self.__tmpRootfsDir(arch))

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
            ts.profile = self._relengSpecDict[arch].profile
            ftFixbug.update_target_settings(ts)
            ftKernel.update_target_settings(ts)
            ftPackageManager.update_target_settings(ts)
            ftServiceManager.update_target_settings(ts)
            ftNoDeprecate.update_target_settings(ts)
            ftPerferGnu.update_target_settings(ts)
            ftPreferBinPkg.update_target_settings(ts)
            ftPreferSystemComponent.update_target_settings(ts)
            ftChrony.update_target_settings(ts)
            ftNetworkManager.update_target_settings(ts)
            ftTailorGit.update_target_settings(ts)
            ftTailorWget.update_target_settings(ts)
            ftTailorRsync.update_target_settings(ts)
            if self._devType in [self.DEV_TYPE_ISO, self.DEV_TYPE_CDROM, self.DEV_TYPE_USB_STICK]:
                ftMemTest.update_target_settings(ts)
            elif self._devType == self.DEV_TYPE_RESCUE_OS:
                # rescue os doesn't has its own grub, so no entry for memtest
                pass
            else:
                assert False
            if c.is_enabled():
                # we use ccache if host uses ccache
                ts.build_opts.ccache = True

            builder = gstage4.Builder(FmConst.programName, s, wdir, ts, verbose_level=0)

        # step
        print("        - Extracting seed stage...")
        with gstage4.seed_stages.GentooStage3Archive(*self._stage3FilesDict[arch]) as ss:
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
        builder.action_create_overlays(overlay_list=[
            gstage4.repositories.UserDefinedOverlay("mirrorshq-overlay", "git", "https://gitee.com/mirrorshq/gentoo-overlay"),
            gstage4.repositories.UserDefinedOverlay("your-own-os-overlay", "git", "https://gitee.com/your-own-os/gentoo-overlay"),
            gstage4.repositories.UserDefinedOverlay("fpemud-overlay", "git", "https://gitee.com/fpemud/fpemud-overlay"),                         # app-admin/fpemud-os-rescuecd-meta
        ])

        # step
        with PrintLoadAvgThread("        - Updating world..."):
            worldSet = {
                "app-admin/eselect",
                "app-admin/fpemud-os-rescuecd-meta",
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
                "sys-boot/grub",            # also required by boot-chain in USB stick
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
                "sys-process/bpytop",
                "sys-process/lsof",
                "sys-process/iotop",
            }
            if self._devType in [self.DEV_TYPE_ISO, self.DEV_TYPE_CDROM, self.DEV_TYPE_USB_STICK]:
                ftMemTest.update_world_set(worldSet)
            elif self._devType == self.DEV_TYPE_RESCUE_OS:
                pass
            else:
                assert False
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
            # builder.add_and_run_custom_action("auto_login", ftGettyAutoLogin.get_custom_action())
            builder.add_and_run_custom_action("set_root_password", gstage4.custom_actions.SetRootPassword("123456"))
            builder.add_and_run_custom_action("remove_usr_src_dir_content", gstage4.custom_actions.RemoveUsrSrcDirectoryContent())

        # step
        print("        - Cleaning up...")
        if True:
            builder.action_cleanup()

        # finish
        builder.finish()
        self._archInfoDict[arch]["completed"] = True

    def exportTargetSystem(self):
        if self._devType == self.DEV_TYPE_ISO:
            assert False
        elif self._devType == self.DEV_TYPE_CDROM:
            assert False
        elif self._devType == self.DEV_TYPE_USB_STICK:
            self._exportToUsbStick()
        elif self._devType == self.DEV_TYPE_RESCUE_OS:
            self._exportToRescueOsDir()
        else:
            assert False

    def _exportToIsoFile(self):
        # all targets have been built
        assert all([x["completed"] for x in self._archInfoDict.values()])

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
            for arch, v in self._archInfoDict.items():
                tmpRootfsDir = self.__tmpRootfsDir(arch)
                dstOsDir = os.path.join("/os", self._archInfoDict[arch]["dirname"])

                f.add_directory(dstOsDir)
                f.add_file(os.path.join(tmpRootfsDir, "boot", "vmlinuz"), os.path.join(dstOsDir, "vmlinuz"))
                f.add_file(os.path.join(tmpRootfsDir, "boot", "initramfs.img"), os.path.join(dstOsDir, "initramfs.img"))
                f.add_file(os.path.join(tmpRootfsDir, "usr", "share", "memtest86+", "memtest.efi64"), os.path.join(dstOsDir, "memtest.efi64"))
                f.add_file(os.path.join(tmpRootfsDir, "usr", "share", "memtest86+", "memtest64.bios"), os.path.join(dstOsDir, "memtest64.bios"))
                FmUtil.makeSquashedRootfsFiles(tmpRootfsDir, dstOsDir)

            # add boot files
            pass

            # write
            iso.write(self._devPath)
        finally:
            iso.close()

    def _exportToUsbStick(self):
        # all targets have been built
        assert all([x["completed"] for x in self._archInfoDict.values()])

        # format USB stick and get its UUID
        partDevPath = FmUtil.formatDisk(self._devPath, partitionType="vfat", partitionLabel=self._diskLabel)
        uuid = FmUtil.getBlkDevUuid(partDevPath)
        if uuid == "":
            raise Exception("can not get FS-UUID for %s" % (partDevPath))

        with TmpMount(partDevPath) as mp:
            # create os directory
            osDir = os.path.join(mp.mountpoint, "os")
            os.mkdir(osDir)

            # install files into usb stick
            for arch, v in self._archInfoDict.items():
                tmpRootfsDir = self.__tmpRootfsDir(arch)
                dstOsDir = os.path.join(osDir, self._archInfoDict[arch]["dirname"])

                os.mkdir(dstOsDir)
                shutil.move(os.path.join(tmpRootfsDir, "boot", "vmlinuz"), dstOsDir)
                shutil.move(os.path.join(tmpRootfsDir, "boot", "initramfs.img"), dstOsDir)
                shutil.copy(os.path.join(tmpRootfsDir, "usr", "share", "memtest86+", "memtest.efi64"), dstOsDir)
                shutil.copy(os.path.join(tmpRootfsDir, "usr", "share", "memtest86+", "memtest64.bios"), dstOsDir)
                FmUtil.makeSquashedRootfsFiles(tmpRootfsDir, dstOsDir)

                # install grub
                if arch == "amd64":
                    s = grub_install.Source(tmpRootfsDir)
                    t = grub_install.Target(grub_install.TargetType.MOUNTED_HDD_DEV, grub_install.TargetAccessMode.W, boot_mount_point=mp)
                    t.install_platform(grub_install.PlatformType.X86_64_EFI, s, removable=True, update_nvram=False)
                    t.install_platform(grub_install.PlatformType.I386_PC, s, rs_codes=False)
                    t.install_data_files(s, locales="*", fonts="*", themes="*")
                elif arch == "arm64":
                    # src = grub_install.Source(base_dir=tmpRootfsDir)
                    # dst = grub_install.Target(boot_dir=mp.mountpoint, hdd_dev=self._devPath)
                    # grub_install.install(src, dst, ["arm64_efi"])
                    assert False
                else:
                    assert False

            # create grub.cfg
            osArchDir = os.path.join("/os", self._archInfoDict["amd64"]["dirname"])      # FIXME
            with open(os.path.join(mp.mountpoint, "grub", "grub.cfg"), "w") as f:
                f.write("set default=0\n")
                f.write("set timeout=90\n")
                f.write("\n")

                f.write("# hold shift to disable gfxterm\n")
                f.write("if ! keystatus --shift; then\n")
                f.write("    if loadfont unicode; then\n")
                f.write('        if [ "${grub_platform}" == "efi" ]; then\n')
                f.write("            insmod efi_gop\n")
                f.write("            insmod efi_uga\n")
                f.write('        elif [ "${grub_platform}" == "pc"]; then\n')
                f.write("            insmod vbe\n")
                f.write('        fi\n')
                f.write("        set gfxmode=auto\n")
                f.write("        insmod gfxterm\n")
                f.write("        terminal_output gfxterm\n")
                f.write('    fi\n')
                f.write('fi\n')
                f.write("\n")

                f.write("menuentry \"Boot %s\" --class gnu-linux --class os {\n" % (self._diskName))
                # f.write("    linux %s/vmlinuz root=/dev/ram0 init=/linuxrc looptype=squashfs loop=%s/rootfs.sqfs cdroot dokeymap docache gk.hw.use-modules_load=1\n" % (osArchDir, osArchDir))            # without gk.hw.use-modules_load=1, squashfs module won't load, sucks
                f.write("    linux %s/vmlinuz root=/dev/ram0 init=/linuxrc looptype=squashfs loop=%s/rootfs.sqfs cdroot dokeymap gk.hw.use-modules_load=1\n" % (osArchDir, osArchDir))            # without gk.hw.use-modules_load=1, squashfs module won't load, sucks
                f.write("    initrd %s/initramfs.img\n" % (osArchDir))
                f.write("}\n")
                f.write("\n")

                f.write("menuentry \"Boot existing OS\" --class os {\n")
                f.write("    set root=(hd0)\n")
                f.write("    chainloader +1\n")
                f.write("}\n")
                f.write("\n")

                f.write('if [ "${grub_platform}" == "efi" ]; then\n')
                f.write("    menuentry \"Run Memtest86+ (RAM test)\" {\n")
                f.write('        chainloader "%s/memtest.efi64"\n' % (osArchDir))
                f.write("    }\n")
                f.write('elif [ "${grub_platform}" == "pc"]; then\n')
                f.write("    menuentry \"Run Memtest86+ (RAM test)\" {\n")
                f.write('        linux "%s/memtest64.bios"\n' % (osArchDir))
                f.write("    }\n")
                f.write('fi\n')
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

                # f.write("insmod all_video\n")
                # f.write("insmod videotest\n")
                # f.write("insmod videoinfo\n")
                # f.write("\n")
                # https://github.com/Jimmy-Z/grub-iso-boot/blob/master/grub.cfg

            # create README.txt
            with open(os.path.join(mp.mountpoint, README_FILENAME), "w") as f:
                buf = README_CONTENT.strip("\n") + "\n"
                buf = buf.replace("%DISK_NAME%", self._diskName)
                f.write(buf)

            # create livecd marker file, genkernel's initrd requires this file
            with open(os.path.join(mp.mountpoint, "livecd"), "w") as f:
                f.write("")

    def _exportToRescueOsDir(self):
        arch = FmUtil.getCpuArch()

        # only current target has been built
        for k, v in self._archInfoDict.items():
            if k == arch:
                assert v["completed"]
            else:
                assert not v["completed"]

        # create os directory
        FmUtil.forceDelete(self._rescueOsSpec.root_dir)
        os.makedirs(self._rescueOsSpec.root_dir)

        # place kernel and initramfs
        shutil.move(os.path.join(self.__tmpRootfsDir(arch), "boot", "vmlinuz"), self._rescueOsSpec.kernel_filepath)
        shutil.move(os.path.join(self.__tmpRootfsDir(arch), "boot", "initramfs.img"), self._rescueOsSpec.initrd_filepath)

        # create livecd marker file, genkernel's initrd requires this file
        markerFile = os.path.join(self._rescueOsSpec.root_dir, "livecd")
        with open(markerFile, "w") as f:
            f.write("")

        # generate rootfs squash image
        sqfsFile, sqfsSumFile = FmUtil.makeSquashedRootfsFiles(self.__tmpRootfsDir(arch), self._rescueOsSpec.root_dir)

        # generate kernel cmdline file
        if self._storageLayout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_EFI:
            assert sqfsFile.startswith("/boot")
            assert markerFile.startswith("/boot")
            kcmdSqfsFile = sqfsFile[len("/boot"):]
            kcmdMarkerFile = markerFile[len("/boot"):]
            # devPath = self._storageLayout.dev_boot
        elif self._storageLayout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_BIOS:
            kcmdSqfsFile = sqfsFile
            kcmdMarkerFile = markerFile
            # devPath = self._storageLayout.dev_rootfs
        else:
            assert False
        with open(self._rescueOsSpec.kernel_cmdline_filepath, "w") as f:
            f.write(" ".join([
                "root=/dev/ram0",
                "init=/linuxrc",
                "looptype=squashfs",
                "loop=%s" % (kcmdSqfsFile),
                "cdroot",
                "cdroot_marker=%s" % (kcmdMarkerFile),
                "dokeymap",
                "gk.hw.use-modules_load=1",            # without gk.hw.use-modules_load=1, squashfs module won't load, sucks
            ]))
            # "docache",
            # "cdroot=UUID=%s" % (FmUtil.getBlkDevUuid(devPath)),

    def __tmpRootfsDir(self, arch):
        return os.path.join(self._tmpDir, "rescd-rootfs-%s" % (arch))


DEV_MIN_SIZE_IN_GB = 1                      # 1GiB

DEV_MIN_SIZE = 1 * 1024 * 1024 * 1024       # 1GiB

README_FILENAME = "README.txt"

README_CONTENT = """
This lists the possible command line options that can be used to tweak the boot
process of this %DISK_NAME%.  This list contains a few options that are built-in
to the kernel, but that have been proven very useful. Also, all options that
start with "do" have a "no" inverse, that does the opposite.  For example, "doscsi"
enables SCSI support in the initial ramdisk boot, while "noscsi" disables it.


Hardware options:
acpi=on         This loads support for ACPI and also causes the acpid daemon to
                be started by the CD on boot.  This is only needed if your
                system requires ACPI to function properly.  This is not
                required for Hyperthreading support.
acpi=off        Completely disables ACPI.  This is useful on some older systems
                and is also a requirement for using APM.  This will disable any
                Hyperthreading support of your processor.
console=X       This sets up serial console access for the CD.  The first
                option is the device, usually ttyS0 on x86, followed by any
                connection options, which are comma separated.  The default
                options are 9600,8,n,1.
dmraid=X        This allows for passing options to the device-mapper RAID
                subsystem.  Options should be encapsulated in quotes.
doapm           This loads APM driver support.  This requires you to also use
                acpi=off.
dopcmcia        This loads support for PCMCIA and Cardbus hardware and also
                causes the pcmcia cardmgr to be started by the CD on boot.
                This is only required when booting from PCMCIA/Cardbus devices.
doscsi          This loads support for most SCSI controllers.  This is also a
                requirement for booting most USB devices, as they use the SCSI
                subsystem of the kernel.
hda=stroke      This allows you to partition the whole hard disk even when your
                BIOS is unable to handle large disks.  This option is only used
                on machines with an older BIOS.  Replace hda with the device
                that is requiring this option.
ide=nodma       This forces the disabling of DMA in the kernel and is required
                by some IDE chipsets and also by some CDROM drives.  If your
                system is having trouble reading from your IDE CDROM, try this
                option.  This also disables the default hdparm settings from
                being executed.
noapic          This disables the Advanced Programmable Interrupt Controller
                that is present on newer motherboards.  It has been known to
                cause some problems on older hardware.
nodetect        This disables all of the autodetection done by the CD,
                including device autodetection and DHCP probing.  This is
                useful for doing debugging of a failing CD or driver.
nodhcp          This disables DHCP probing on detected network cards.  This is
                useful on networks with only static addresses.
nodmraid        Disables support for device-mapper RAID, such as that used for
                on-board IDE/SATA RAID controllers.
nofirewire      This disables the loading of Firewire modules.  This should
                only be necessary if your Firewire hardware is causing
                a problem with booting the CD.
nogpm           This diables gpm console mouse support.
nohotplug       This disables the loading of the hotplug and coldplug init
                scripts at boot.  This is useful for doing debugging of a
                failing CD or driver.
nokeymap        This disables the keymap selection used to select non-US
                keyboard layouts.
nolapic         This disables the local APIC on Uniprocessor kernels.
nosata          This disables the loading of Serial ATA modules.  This is used
                if your system is having problems with the SATA subsystem.
nosmp           This disables SMP, or Symmetric Multiprocessing, on SMP-enabled
                kernels.  This is useful for debugging SMP-related issues with
                certain drivers and motherboards.
nosound         This disables sound support and volume setting.  This is useful
                for systems where sound support causes problems.
nousb           This disables the autoloading of USB modules.  This is useful
                for debugging USB issues.
slowusb         This adds some extra pauses into the boot process for slow
                USB CDROMs, like in the IBM BladeCenter.

Volume/Device Management:
doevms          This enables support for IBM's pluggable EVMS, or Enterprise
                Volume Management System.  This is not safe to use with lvm2.
dolvm           This enables support for Linux's Logical Volume Management.
                This is not safe to use with evms2.

Screen reader access:
speakup.synth=synth  starts speakup using a given synthesizer.
                     supported synths are acntpc, acntsa, apollo, audptr, bns,
                     decext, dectlk, dtlk, keypc, ltlk, spkout and txprt.
                     Also, soft is supported for software speech and dummy is
                     supported for testing.
speakup.quiet=1      sets the synthesizer not to speak until a key is pressed.
speakup_SYNTH.port=n sets the port for internal synthesizers.
speakup_SYNTH.ser=n  sets the serial port for external synthesizers.

Other options:
debug           Enables debugging code.  This might get messy, as it displays
                a lot of data to the screen.
docache         This caches the entire runtime portion of the CD into RAM,
                which allows you to umount /mnt/cdrom and mount another CDROM.
                This option requires that you have at least twice as much
                available RAM as the size of the CD.
doload=X        This causes the initial ramdisk to load any module listed, as
                well as dependencies.  Replace X with the module name.
                Multiple modules can be specified by a comma-separated list.
dosshd          Starts sshd on boot, which is useful for unattended installs.
passwd=foo      Sets whatever follows the equals as the root password, which
                is required for dosshd since we scramble the root password.
noload=X        This causes the initial ramdisk to skip the loading of a
                specific module that may be causing a problem.  Syntax matches
                that of doload.
nonfs           Disables the starting of portmap/nfsmount on boot.
nox             This causes an X-enabled LiveCD to not automatically start X,
                but rather, to drop to the command line instead.
scandelay       This causes the CD to pause for 10 seconds during certain
                portions the boot process to allow for devices that are slow to
                initialize to be ready for use.
scandelay=X     This allows you to specify a given delay, in seconds, to be
                added to certain portions of the boot process to allow for
                devices that are slow to initialize to be ready for use.
                Replace X with the number of seconds to pause.
"""
