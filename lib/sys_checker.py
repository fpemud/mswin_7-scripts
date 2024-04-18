#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import re
import pwd
import glob
import time
import stat
import shutil
import procfs
import ntplib
import pathlib
import filecmp
import gstage4
import strict_pgs
import strict_fsh
import strict_hdds
import strict_hwcfg
import configparser
from fm_util import FmUtil
from fm_util import CcacheLocalService
from fm_util import TmpMount
from fm_param import FmConst
from helper_bbki import BbkiWrapper
from helper_bbki import BootDirWriter
from helper_pkg_warehouse import PkgWarehouse
from helper_pkg_warehouse import RepositoryCheckError
from helper_pkg_warehouse import OverlayCheckError
from helper_pkg_warehouse import CloudOverlayDb
from helper_pkg_merger import PkgMerger
from helper_installcd import TargetFeatureFpemudOs


# TODO:
# 3. ssd io scheduler check
# 7. systemd unit files reference not-exist service or target file
# 8. check mount option for boot device
# 9. should not have uid/gid without name
# *. remove "default" routing table from /etc/iproute2/rt_tables, remove "32767:  from all lookup default" rule (is it set by kernel?)
# *. hardware check: monitor config by ddcci
# *. install and uninstall all in_focus packages (ensure they are installable)
# *. don't enable non-critical INTEL and AMD cpu kernel option (it's a general TODO item, not related to sysman-check)
# *. check dmesg for "end_request: I/O error, dev 03:06 (sda), sector"
# *. mounting everything except /dev with the nodev mount option
# *. no multi-seat, it is broken on linux because there's no way to *hide* device from a seat, and there's no way to restrict access to device for a seat (only for a user).

# *. verify cups setup is fresh and easy
#    if printer is exported:
#       non-network printer exist and only non-network printer can be exported
#    if printer is not exported:
#       do nothing
# *. no virtual-printer is allowed. virtual-printer is a mis-use of print framework, they should be implemented as other forms

# *. no abstract unix domain socket should exist (https://utcc.utoronto.ca/~cks/space/blog/linux/SocketAbstractNamespace?showcomments, comment's from Lennart)
# *. no direcotry is mounted more than once
# *. check geolocation and timezone matchness. no auto-fix, timezone should be auto-updated.
# *. check no realtime process or at least only kernel threads can be realtime.

# *. noop i/o scheduler should be used when I'm a VM
# *. bfq should be used for all harddisk (http://phoronix.com/scan.php?page=article&item=linux-420-io&num=3), low_latency should be enabled
# *. scsi_mod.use_blk_mq=1   what is it?

# *. btrfs-scrub
# *. btrfs find duplicate blocks
# *. btrfs check fragmentation status
# *. disable copy-on-write for single files/directories

# FIXME:
# *. for Sony 1000-MX3 headset: only use A2DP + AVCRP profile. don't use HSP/HFP profile.
# *.                            don't use it's microphone, use the microphone in camera.
# *. enable mSBC, SBC-XQ codec in pipewire? why not enable by default? won't auto downgrade to CVSD?
# *. enable bluez experimental API?
# *. check battery level (we don't use upower to display battery level in realtime), or use richman daemon?
# *. only use bluez "bredr"? "dual" and "le" is not stable?
# *. disable LE
# *. enable bluez5.hw-volume [hfp_hfs hsp_hs ad2p_sink hfp_ag, hsp_ag, a2dp_source]?

# *. no RootDirectory in systemd service files
# *. no ReadOnlyDirectories and InaccessibleDirectories in systemd service files

# *. no .mount service
# *. no .automount service

# shared-mime-info extra files:
# *. ~/.local/share/mime/
# *. mimeapps.list in many locations
# *. ~/.local/share/applications/mimeapps.list, ~/.local/share/applications/defaults.list symlink?
# *. desktop-mimeapps.list in many locations

# use ~/.config/git/config, don't use ~/.gitconfig

# all processes within a systemd service should belong to one process group, and the systemd service main process should be group leader
# all processes within a systemd service should belong to one session? systemd service main process should be session leader?

# no xwayland process is allowed

# environment variable cruft find (how to check it? using /proc? with every process father-son inspected?):
# env-var is case sensitive
#   yes:
#   *. PATH
#   *. ROOTPATH                                 ??
#   *. USER
#   *. SHELL
#   *. TERM
#   *. TERMCAP                                  ??
#   *. COLUMNS, LINES
#   *. EDITOR                                   ??
#   *. PAGER                                    ??
#   *. MANPATH                                  ??
#   *. OSTYPE                                   ??
#   *. PS1                                      bash specific?
#   *. HISTFILESIZE                             bash specific?
#   *. PWD, OLDPWD
#   *. HOSTNAME
#   *. HOME
#   *. MAIL                                                                  it is set by pam_mail.so, should be removed
#   *. EMAIL                              ??
#   *. LANG
#   *. LANGUAGE
#   *. LC_ALL, LC_CTYPE, LC_NUMERIC, LC_TIME, LC_COLLATE, LC_MONETARY, LC_MESSAGES, LC_PAPER, LC_NAME, LC_ADDRESS, LC_TELEPHONE, LC_MEASUREMENT, LC_IDENTIFICATION
#   *. TZ, TZDIR                                ??
#   *. DISPLAY, WAYLAND_DISPLAY
#   *. LS_COLORS                                who and when set it?
#   *. _                                        ??
#   *. JAVA_HOME
#   *. http_proxy, ftp_proxy, https_proxy
#   *. XDG_CURRENT_DESKTOP, XDG_RUNTIME_DIR
#   *. XDG_SEAT
#   no:
#   *. LOGNAME                                  ??
#   *. POSIXLY_CORRECT                          ??
#   *. HOSTALIASES                              ??
#   *. KDE_FULL_SESSION, KDEDIRS
#   *. DESKTOP_SESSION
#   *. XDG_VTNR
#   *. XDG_SESSION_ID, XDG_SESSION_CLASS, XDG_SESSION_TYPE, XDG_SESSION_DESKTOP
#   *. XDG_DATA_HOME, XDG_CONFIG_HOME, XDG_DATA_DIRS, XDG_CONFIG_DIRS, XDG_CACHE_HOME
#   *. WINDOW_MANAGER
#   *. VISUAL
#   *. DE
#   *. BROWSER
#   *. NAUTILUS_SCRIPT_SELECTED_FILE_PATHS, NAUTILUS_SCRIPT_SELECTED_URIS, NAUTILUS_SCRIPT_CURRENT_URI, NAUTILUS_SCRIPT_WINDOW_GEOMETRY
#   *. CC, CXX, CFLAGS, CXXFLAGS, LIBRARY_PATH, INCLUDE, CPATH, LDPATH
#   *. SDL_VIDEO_FULLSCREEN_DISPLAY
#   *. CONFIG_PROTECT, CONFIG_PROTECT_MASK
#   *.
#   optional?:
#   *. MANPATH
#   *. INFODIR
#   *. LD_LIBRARY_PATH
#   *. LD_PRELOAD
#   *. TMPDIR

# other:
# CG_COMPILER_EXE=/opt/bin/cgc
# CG_INC_PATH=/opt/nvidia-cg-toolkit/include
# CG_LIB_PATH=/opt/nvidia-cg-toolkit/lib:/opt/nvidia-cg-toolkit/lib64
# CONFIG_PROTECT=/etc/stunnel/stunnel.conf /usr/share/gnupg/qualified.txt /usr/share/config /var/lib/i2pd/certificates
# CONFIG_PROTECT_MASK=/etc/sandbox.d /etc/php/cli-php8.2/ext-active/ /etc/php/cgi-php8.2/ext-active/ /etc/php/apache2-php8.2/ext-active/ /etc/php/fpm-php8.2/ext-active/ /etc/php/phpdbg-php8.2/ext-active/ /etc/fonts/fonts.conf /etc/gentoo-release /etc/dconf /etc/ca-certificates.conf /etc/revdep-rebuild
# EDITOR=nano
# FLTK_DOCDIR=/usr/share/doc/fltk-1.3.5-r4/html
# GSETTINGS_BACKEND=dconf
# INFOPATH=/usr/share/gcc-data/x86_64-pc-linux-gnu/12/info:/usr/share/binutils-data/x86_64-pc-linux-gnu/2.39/info:/usr/share/info
# LANG=C.utf8
# LESS=-R -M --shift 5
# LESSOPEN=|lesspipe %s
# LEX=flex
# LV2_PATH=/usr/lib64/lv2
# MANPAGER=manpager
# MANPATH=/usr/share/gcc-data/x86_64-pc-linux-gnu/12/man:/usr/share/binutils-data/x86_64-pc-linux-gnu/2.39/man:/usr/lib64/php8.2/man/:/usr/local/share/man:/usr/share/man:/usr/lib/rust/man:/usr/lib/llvm/15/share/man:/usr/lib/llvm/14/share/man:/etc/eselect/wine/share/man
# MOZ_GMP_PATH=/usr/lib64/nsbrowser/plugins/gmp-gmpopenh264/system-installed
# PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/opt/bin:/usr/lib/llvm/15/bin:/usr/lib/llvm/14/bin:/opt/nvidia-cg-toolkit/bin:/etc/eselect/wine/bin
# ROOTPATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/opt/bin:/usr/lib/llvm/15/bin:/usr/lib/llvm/14/bin:/opt/nvidia-cg-toolkit/bin
# TOR_SOCKS_HOST=127.0.0.1
# TOR_SOCKS_IPC_PATH=/run/tor/socks
# TOR_SOCKS_PORT=9150
# XDG_CONFIG_DIRS=/etc/xdg
# XDG_DATA_DIRS=/usr/local/share:/usr/share:/etc/eselect/wine/share

# BASH=/bin/bash
# BASHOPTS=checkwinsize:cmdhist:complete_fullquote:expand_aliases:extquote:force_fignore:globasciiranges:globskipdots:histappend:hostcomplete:interactive_comments:no_empty_cmd_completion:patsub_replacement:progcomp:promptvars:sourcepath
# BASH_ALIASES=()
# BASH_ARGC=([0]="0")
# BASH_ARGV=()
# BASH_CMDS=()
# BASH_LINENO=()
# BASH_LOADABLES_PATH=/usr/local/lib/bash:/usr/lib/bash:/opt/local/lib/bash:/usr/pkg/lib/bash:/opt/pkg/lib/bash:.
# BASH_SOURCE=()
# BASH_VERSINFO=([0]="5" [1]="2" [2]="15" [3]="1" [4]="release" [5]="x86_64-pc-linux-gnu")
# BASH_VERSION='5.2.15(1)-release'
# CG_COMPILER_EXE=/opt/bin/cgc
# CG_INC_PATH=/opt/nvidia-cg-toolkit/include
# CG_LIB_PATH=/opt/nvidia-cg-toolkit/lib:/opt/nvidia-cg-toolkit/lib64
# COLORFGBG='15;0'
# COLORTERM=truecolor
# COLUMNS=253
# CONFIG_PROTECT='/etc/stunnel/stunnel.conf /usr/share/gnupg/qualified.txt /usr/share/config /var/lib/i2pd/certificates'
# CONFIG_PROTECT_MASK='/etc/sandbox.d /etc/php/cli-php8.2/ext-active/ /etc/php/cgi-php8.2/ext-active/ /etc/php/apache2-php8.2/ext-active/ /etc/php/fpm-php8.2/ext-active/ /etc/php/phpdbg-php8.2/ext-active/ /etc/fonts/fonts.conf /etc/gentoo-release /etc/dconf /etc/ca-certificates.conf /etc/revdep-rebuild'
# DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus
# DIRSTACK=()
# DISPLAY=:0
# EDITOR=nano
# EUID=1000
# FLTK_DOCDIR=/usr/share/doc/fltk-1.3.5-r4/html
# GCC_SPECS=
# GIO_LAUNCHED_DESKTOP_FILE=/usr/share/applications/qterminal.desktop
# GIO_LAUNCHED_DESKTOP_FILE_PID=1308
# GREETD_SOCK=/run/greetd-881.sock
# GROUPS=()
# GSETTINGS_BACKEND=dconf
# HISTFILE=/home/fpemud/.bash_history
# HISTFILESIZE=500
# HISTSIZE=500
# HOME=/home/fpemud
# HOSTNAME=fpemud-workstation
# HOSTTYPE=x86_64
# IFS=$' \t\n'
# INFOPATH=/usr/share/gcc-data/x86_64-pc-linux-gnu/12/info:/usr/share/binutils-data/x86_64-pc-linux-gnu/2.39/info:/usr/share/info
# LANG=C.utf8
# LANGUAGE=
# LESS='-R -M --shift 5'
# LESSOPEN='|lesspipe %s'
# LEX=flex
# LINES=69
# LOGNAME=fpemud
# LS_COLORS='rs=0:di=01;34:ln=01;36:mh=00:pi=40;33:so=01;35:do=01;35:bd=40;33;01:cd=40;33;01:or=01;05;37;41:mi=01;05;37;41:su=37;41:sg=30;43:ca=00:tw=30;42:ow=34;42:st=37;44:ex=01;32:*.tar=01;31:*.tgz=01;31:*.arc=01;31:*.arj=01;31:*.taz=01;31:*.lha=01;31:*.lz4=01;31:*.lzh=01;31:*.lzma=01;31:*.tlz=01;31:*.txz=01;31:*.tzo=01;31:*.t7z=01;31:*.zip=01;31:*.z=01;31:*.dz=01;31:*.gz=01;31:*.lrz=01;31:*.lz=01;31:*.lzo=01;31:*.xz=01;31:*.zst=01;31:*.tzst=01;31:*.bz2=01;31:*.bz=01;31:*.tbz=01;31:*.tbz2=01;31:*.tz=01;31:*.deb=01;31:*.rpm=01;31:*.jar=01;31:*.war=01;31:*.ear=01;31:*.sar=01;31:*.rar=01;31:*.alz=01;31:*.ace=01;31:*.zoo=01;31:*.cpio=01;31:*.7z=01;31:*.rz=01;31:*.cab=01;31:*.wim=01;31:*.swm=01;31:*.dwm=01;31:*.esd=01;31:*.avif=01;35:*.jpg=01;35:*.jpeg=01;35:*.mjpg=01;35:*.mjpeg=01;35:*.gif=01;35:*.bmp=01;35:*.pbm=01;35:*.pgm=01;35:*.ppm=01;35:*.tga=01;35:*.xbm=01;35:*.xpm=01;35:*.tif=01;35:*.tiff=01;35:*.png=01;35:*.svg=01;35:*.svgz=01;35:*.mng=01;35:*.pcx=01;35:*.mov=01;35:*.mpg=01;35:*.mpeg=01;35:*.m2v=01;35:*.mkv=01;35:*.webm=01;35:*.webp=01;35:*.ogm=01;35:*.mp4=01;35:*.m4v=01;35:*.mp4v=01;35:*.vob=01;35:*.qt=01;35:*.nuv=01;35:*.wmv=01;35:*.asf=01;35:*.rm=01;35:*.rmvb=01;35:*.flc=01;35:*.avi=01;35:*.fli=01;35:*.flv=01;35:*.gl=01;35:*.dl=01;35:*.xcf=01;35:*.xwd=01;35:*.yuv=01;35:*.cgm=01;35:*.emf=01;35:*.ogv=01;35:*.ogx=01;35:*.cfg=00;32:*.conf=00;32:*.diff=00;32:*.doc=00;32:*.ini=00;32:*.log=00;32:*.patch=00;32:*.pdf=00;32:*.ps=00;32:*.tex=00;32:*.txt=00;32:*.aac=00;36:*.au=00;36:*.flac=00;36:*.m4a=00;36:*.mid=00;36:*.midi=00;36:*.mka=00;36:*.mp3=00;36:*.mpc=00;36:*.ogg=00;36:*.ra=00;36:*.wav=00;36:*.oga=00;36:*.opus=00;36:*.spx=00;36:*.xspf=00;36:*~=00;90:*#=00;90:*.bak=00;90:*.old=00;90:*.orig=00;90:*.part=00;90:*.rej=00;90:*.swp=00;90:*.tmp=00;90:*.dpkg-dist=00;90:*.dpkg-old=00;90:*.ucf-dist=00;90:*.ucf-new=00;90:*.ucf-old=00;90:*.rpmnew=00;90:*.rpmorig=00;90:*.rpmsave=00;90:'
# LV2_PATH=/usr/lib64/lv2
# MACHTYPE=x86_64-pc-linux-gnu
# MAIL=/var/mail/fpemud
# MAILCHECK=60
# MANPAGER=manpager
# MANPATH=/usr/share/gcc-data/x86_64-pc-linux-gnu/12/man:/usr/share/binutils-data/x86_64-pc-linux-gnu/2.39/man:/usr/lib64/php8.2/man/:/usr/local/share/man:/usr/share/man:/usr/lib/rust/man:/usr/lib/llvm/15/share/man:/usr/lib/llvm/14/share/man:/etc/eselect/wine/share/man
# MOTD_SHOWN=pam
# MOZ_GMP_PATH=/usr/lib64/nsbrowser/plugins/gmp-gmpopenh264/system-installed
# OLDPWD=/home/fpemud
# OPTERR=1
# OPTIND=1
# OSTYPE=linux-gnu
# PAGER=/usr/bin/less
# PATH=/usr/local/sbin:/usr/local/bin:/usr/bin:/opt/bin:/usr/lib/llvm/15/bin:/usr/lib/llvm/14/bin:/opt/nvidia-cg-toolkit/bin:/etc/eselect/wine/bin
# PIPESTATUS=([0]="1")
# PPID=1308
# PS1='\[\033]0;\u@\h:\w\007\]\[\033[01;32m\]\u@\h\[\033[01;34m\] \w \$\[\033[00m\] '
# PS2='> '
# PS4='+ '
# PWD=/etc/environment.d
# SHELL=/bin/bash
# SHELLOPTS=braceexpand:emacs:hashall:histexpand:history:interactive-comments:monitor
# SHLVL=1
# TERM=xterm-256color
# TOR_SOCKS_HOST=127.0.0.1
# TOR_SOCKS_IPC_PATH=/run/tor/socks
# TOR_SOCKS_PORT=9150
# UID=1000
# USER=fpemud
# WAYFIRE_CONFIG_FILE=/home/fpemud/.config/wayfire.ini
# WAYLAND_DISPLAY=wayland-1
# WINDOWID=0
# XCURSOR_SIZE=24
# XDG_CONFIG_DIRS=/etc/xdg
# XDG_DATA_DIRS=/usr/local/share:/usr/share:/etc/eselect/wine/share
# XDG_RUNTIME_DIR=/run/user/1000
# XDG_SEAT=seat-main
# XDG_SESSION_CLASS=user
# XDG_SESSION_ID=1
# XDG_SESSION_TYPE=wayland
# _=set
# _JAVA_AWT_WM_NONREPARENTING=1

# MAIL_DIR, ENV_SUPATH, and ENV_PATH

# *. validate all user written desktop files using desktop-file-validate executable

#
# exception rules:
# 1. use "printError" than "raise exception" if possible
# 2. no "printError" in basicCheck()


class FmSysChecker:

    def __init__(self, param):
        self.param = param
        self.machine = strict_hwcfg.probe()
        self.pkgwh = PkgWarehouse()
        self.infoPrinter = None
        self.bAutoFix = False

        self.ftFixbug = gstage4.target_features.FixBugs()
        self.ftKernel = gstage4.target_features.UseBbki()
        self.ftPackageManager = gstage4.target_features.UsePortage()
        self.ftServiceManager = gstage4.target_features.UseSystemd()
        self.ftAcceptAllLicenses = gstage4.target_features.AcceptAllLicenses()
        self.ftNoDeprecate = gstage4.target_features.NotUseDeprecatedPackagesAndFunctions()
        self.ftUsrMerge = gstage4.target_features.UsrMerge(merge_sbin=True)
        self.ftDeNeutral = gstage4.target_features.DesktopEnvironmentNeutral()
        self.ftUseCapability = gstage4.target_features.UseCapability()
        self.ftUseGnomeKeyring = gstage4.target_features.UseGnomeKeyring()
        self.ftPreferGnu = gstage4.target_features.PreferGnuAndGpl()
        self.ftPreferSystemComponent = gstage4.target_features.PreferSystemComponent()
        self.ftPreferWayland = gstage4.target_features.PreferWayland(xwayland=True)
        self.ftPreferPipewire = gstage4.target_features.PreferPipewire(with_pulseaudio=True, with_jack=False, with_direct_alsa=True)
        self.ftPreferBlockDeviceUAccess = gstage4.target_features.PreferBlockDeviceUAccess()
        self.ftNoVt = gstage4.target_features.NotUseVT()
        self.ftDisablePcSpeaker = gstage4.target_features.DisablePcSpeaker()            # FIXME
        self.ftDisableFstab = gstage4.target_features.DisableFstab()
        self.ftSupportAll = [
            gstage4.target_features.SupportAllVideoFormat(),
            gstage4.target_features.SupportAllAudioFormat(),
            gstage4.target_features.SupportAllImageFormat(),
            gstage4.target_features.SupportAllDocumentFormat(),
            gstage4.target_features.SupportAllCompressFormat(),
            gstage4.target_features.SupportAllGraphicsApi(),
        ]
        self.ftMemTest = gstage4.target_features.MemTest()
        self.ftChrony = gstage4.target_features.Chrony(exclusive=True)
        self.ftNetworkManager = gstage4.target_features.NetworkManager(exclusive=True)
        self.ftUseAllQemuTargets = gstage4.target_features.UseAllQemuTargets()
        self.ftNoPolkit = gstage4.target_features.NotUsePolicyKit()
        self.ftNoLogrotate = gstage4.target_features.NotUseLogrotate()
        self.ftNoSudo = gstage4.target_features.NotUseSudo()
        self.ftTailorBaselayout = gstage4.target_features.TailorBaselayout(remove_items=[
            "/etc/shells",
        ])
        self.ftTailorSystemd = gstage4.target_features.TailorSystemd(
            disable_items=[
                "systemd-udevd-socket-activation",
                "kmod-static-nodes",
            ],
            remove_items=[
                "systemd-battery-check",
                "systemd-boot",
                "systemd-coredump",                         # diagnosing things are beyound us
                "systemd-dissect",
                "systemd-hostnamed",                        # we don't change hostname dynamically
                "systemd-firstboot",
                "systemd-kexec",
                "systemd-localed",                          # eselect is enough
                "systemd-machined",
                "systemd-networkd",
                "systemd-oomd",
                "systemd-portabled",
                "systemd-pstore",
                "systemd-resolvd",
                "systemd-storagetm",
                "systemd-sysext",
                "systemd-sysupdate",
                "systemd-sysusers",
                "systemd-timedated",                        # eselect is enough
                "systemd-timesyncd",                        # chrony is better
                "systemd-update",
                "systemd-userdbd",
                "fstab",
                "fs-operations",
                "ldconfig.service",                         # we update ld cache during package install, not system boot
            ]
        )
        self.ftTailorShadow = gstage4.target_features.TailorShadow(remove_items=[
            "logoutd",                                  # we don't use /etc/porttime
            "chfn",                                     # we don't use user finger info, it's too old and too limited
            "chsh",                                     # FIXME: we use a simpler implementation
            "expiry",                                   # we don't use password expiry
            "groupmems",                                # we use strict_pgs, no extra member is allowed for a user's primary group
            "old-group-operations",
        ])
        self.ftTailorAvahi = gstage4.target_features.TailorAvahi(disable_items=[
            "auto-activation",
        ])
        self.ftTailorEselect = gstage4.target_features.TailorEselect(remove_items=[
            "kernel-module",
            "rc-module",
        ])
        self.ftTailorGit = gstage4.target_features.TailorGit(add_items=[
            "http-connection-timeout-extension",
            "robust-extension",
        ])
        self.ftTailorWget = gstage4.target_features.TailorWget(add_items=[
            "robust-extension",
        ])
        self.ftTailorRsync = gstage4.target_features.TailorRsync(add_items=[
            "robust-extension",
        ])
        self.ftTailorChrony = gstage4.target_features.TailorChrony(add_items=[
            "ntp-units",
        ])
        self.ftUseGogMirror = gstage4.target_features.UseGogMirror()
        self.ftUseHbMirror = gstage4.target_features.UseHbMirror()
        self.ftUseHuggingFaceMirror = gstage4.target_features.UseHuggingFaceMirror()
        self.ftSystemService = gstage4.target_features.AddSystemServiceUseFlag()
        self.ftFpemudOs = TargetFeatureFpemudOs()

    def basicCheck(self):
        self._checkPortageCfg(bFullCheck=False)
        self._checkBbkiCfg(bFullCheck=False)
        self._checkRepositories(bFullCheck=False)
        self._checkOverlays(False, bFullCheck=False)

    def basicCheckWithOverlayContent(self):
        self._checkPortageCfg(bFullCheck=False)
        self._checkBbkiCfg(bFullCheck=False)
        self._checkRepositories(bFullCheck=False)
        self._checkOverlays(True, bFullCheck=False)

    def fullCheck(self, bAutoFix, deepHardwareCheck, deepFileSystemCheck):
        self.bAutoFix = bAutoFix
        self.infoPrinter = self.param.infoPrinter

        self._checkEnvironmentVariables()       # dynamic system status

        try:
            layout = None

            with self.infoPrinter.printInfoAndIndent(">> Preparing..."):
                self.basicCheck()
                layout = strict_hdds.get_storage_layout()

            if self.param.runMode in ["normal", "setup"]:
                with self.infoPrinter.printInfoAndIndent(">> Checking hardware..."):
                    self._checkHarddisks(layout.get_disk_list(), deepHardwareCheck)
                    self._checkCooling()
                    self._checkHwcfg()

            if self.param.runMode in ["normal", "setup"]:
                with self.infoPrinter.printInfoAndIndent(">> Checking storage layout..."):
                    self._checkStorageLayout(layout)

            with self.infoPrinter.printInfoAndIndent(">> Checking file system layout..."):
                with self.infoPrinter.printInfoAndIndent("- Check rootfs..."):
                    self._checkRootfsLayout(deepFileSystemCheck)
                if self.param.runMode in ["normal", "setup"]:
                    with self.infoPrinter.printInfoAndIndent("- Check premount rootfs..."):
                        self._checkPreMountRootfsLayout(layout)

            with self.infoPrinter.printInfoAndIndent(">> Checking BIOS, bootloader, kernel and initramfs..."):
                bbkiObj = BbkiWrapper(layout)
                with self.infoPrinter.printInfoAndIndent("- Check config..."):
                    bbkiObj.check_config(auto_fix=self.bAutoFix, error_callback=self.infoPrinter.printError)
                with self.infoPrinter.printInfoAndIndent("- Check boot entries..."):
                    if self.bAutoFix:
                        with BootDirWriter(layout):
                            bbkiObj.check_boot_entry_files(auto_fix=self.bAutoFix, error_callback=self.infoPrinter.printError)
                    else:
                        bbkiObj.check_boot_entry_files(auto_fix=self.bAutoFix, error_callback=self.infoPrinter.printError)

            with self.infoPrinter.printInfoAndIndent(">> Checking operating system..."):
                with self.infoPrinter.printInfoAndIndent("- Check system configuration..."):
                    self._checkCpuFreqDriver()              # config in /sys
                    self._checkHostsFile()                  # config in /etc
                    self._checkNsswitchFile()               # config in /etc
                    self._checkSystemLocale()               # config in /etc
                    # self._checkPamCfgFiles()
                    self._checkEtcOnlyUserCreatedFiles()
                    self._checkEtcLmSensorsCfgFiles()
                    self._checkEtcUdevRuleFiles()
                    self._checkCcacheFilesAndDirectories()
                    self._checkServiceFiles()
                    self._checkPortageCfg()
                    self._checkBbkiCfg()
                    self._checkSystemServices()
                    self._checkSystemTime()                 # dynamic system status
                    self._checkUserLinger()
                    self._checkNoKmodStaticNodes()
                    self._checkTmpFiles()
                    self._checkEnvironmentVariables()       # dynamic system status
                    self._checkPkgConfig()
                    self._checkBarkspider()
                with self.infoPrinter.printInfoAndIndent("- Check package repositories & overlays..."):
                    self._checkPortagePkgwhCfg()
                    self._checkRepositories()
                    self._checkOverlays(True)
                    self._checkNews()
                    self._checkWorldFile()
                    self._checkRedundantRepositoryAndOverlay()
                with self.infoPrinter.printInfoAndIndent("- Check users and groups..."):
                    self._checkSysUsers()
                    self._checkUsersAndGroups()

            with self.infoPrinter.printInfoAndIndent(">> Checking software packages..."):
                for pkgNameVer in sorted(FmUtil.portageGetInstalledPkgAtomList(FmConst.portageDbDir)):
                    with self.infoPrinter.printInfoAndIndent("- Package %s:" % (pkgNameVer), bRecallable=True):
                        self._checkPackageContentFile(pkgNameVer)
                        self._checkPackageFileScope(pkgNameVer)
                        self._checkPackageMd5(pkgNameVer)
                        self._checkPkgByScript(pkgNameVer)
        finally:
            self.infoPrinter = None
            self.bAutoFix = False

    def _checkHarddisks(self, diskList, deepCheck):
        # hardware check
        if not deepCheck:
            for hdd in diskList:
                with self.infoPrinter.printInfoAndIndent("- Doing basic hardware check for %s(%s)" % (hdd, FmUtil.getBlkDevModel(hdd))):
                    rc, out = FmUtil.cmdCallWithRetCode("smartctl", "-H", hdd)
                    if re.search("failure", out, re.I) is not None:
                        self.infoPrinter.printError("HDD health check failed! Run \"smartctl -H %s\" to do future inspection!" % (hdd))
        else:
            with self.infoPrinter.printInfoAndIndent("- Starting extensive hardware test for %s(%s)" % (hdd, FmUtil.getBlkDevModel(hdd))):
                tlist2 = list(diskList)
                for hdd in diskList:
                    try:
                        rc, out = FmUtil.cmdCallWithRetCode("smartctl", "-t", "long", hdd)
                        if rc == 0:
                            m = re.search("Please wait ([0-9]+) minutes for test to complete\\.", out, re.M)
                            if m is None:
                                raise Exception("")
                            self.infoPrinter.printInfo("Test on %s(%s) started, %s minutes needed." % (hdd, FmUtil.getBlkDevModel(hdd), m.group(1)))
                        elif rc == 4:
                            self.infoPrinter.printInfo("Test on %s(%s) started. Why it is already in progress?" % (hdd, FmUtil.getBlkDevModel(hdd)))
                        else:
                            raise Exception("")
                    except:
                        self.infoPrinter.printError("Failed to start test on %s(%s)!" % (hdd, FmUtil.getBlkDevModel(hdd)))
                        FmUtil.cmdCallIgnoreResult("smartctl", "-X", hdd)
                        tlist2.remove(hdd)

            with self.infoPrinter.printInfoAndIndent("- Waiting..."):
                try:
                    last_progress = 0
                    while tlist2 != []:
                        time.sleep(60 * 5)
                        min_progress = None
                        for hdd in list(tlist2):
                            out = FmUtil.cmdCall("smartctl", "-l", "selftest", hdd)
                            if re.search("# 1\\s+Extended offline\\s+Completed without error\\s+.*", out, re.M) is not None:
                                self.infoPrinter.printInfo("Test on %s finished." % (hdd))
                                tlist2.remove(hdd)
                                continue
                            m = re.search("# 1\\s+Extended offline\\s+Self-test routine in progress\\s+([0-9]+)%.*", out, re.M)
                            if m is None:
                                self.infoPrinter.printInfo("Test on %s failed. Run \"smartctl -l selftest %s\" to do future inspection." % (hdd, hdd))
                                tlist2.remove(hdd)
                                continue
                            if min_progress is None:
                                min_progress = 100
                            min_progress = min(min_progress, 100 - int(m.group(1)))
                        if min_progress is not None and min_progress > last_progress:
                            self.infoPrinter.printInfo("Test progress: %d%%" % (min_progress))
                            last_progress = min_progress
                finally:
                    for hdd in tlist2:
                        FmUtil.cmdCallIgnoreResult("smartctl", "-X", hdd)

    def _checkCooling(self):
        # FIXME: check temperature event, too high, cpu throttle, gpu throttle... (_checkCooling)

        with self.infoPrinter.printInfoAndIndent("- Checking cooling system..."):
            # check cpu thermal throttle history
            for fullfn in glob.glob("/sys/devices/system/cpu/cpu*/thermal_throttle/*_throttle_count"):
                count = int(pathlib.Path(fullfn).read_text().rstrip("\n"))
                if count != 0:
                    self.infoPrinter.printError("\"%s\" is not 0." % (fullfn))

    def _checkHwcfg(self):
        # FIXME: should move all hardware check into self.machine and self.machine.get_components()
        with self.infoPrinter.printInfoAndIndent("- Checking hardware configuration..."):
            self.machine.check(auto_fix=self.bAutoFix, error_callback=self.infoPrinter.printError)

    def _checkStorageLayout(self, layout):
        with self.infoPrinter.printInfoAndIndent("- Checking storage layout"):
            def __errCb(checkCode, message):
                self.infoPrinter.printError(message)

            layout.check(auto_fix=self.bAutoFix, error_callback=__errCb)
            if layout.name in ["bios-ext4", "efi-ext4", "efi-bcache-btrfs", "efi-bcachefs"]:
                layout.opt_check("swap", auto_fix=self.bAutoFix, error_callback=__errCb)
            if layout.name == "efi-bcache-btrfs":
                layout.opt_check("bcache-write-mode", "writeback", auto_fix=self.bAutoFix, error_callback=__errCb)
            if True:
                layout.opt_check("mount-write-mode", auto_fix=False, error_callback=__errCb)    # we don't do auto-fix here, user may want to keep this state

            disallowedMntOpts = ["atime", "relatime", "nodiratime"]
            for mntEntry in layout.get_mount_entries():
                for mo in disallowedMntOpts:
                    if mo in mntEntry.mnt_opt_list:
                        self.infoPrinter.printError("%s should not be enabled for mount point \"%s\"." % (mo, mntEntry.mountpoint))

        with self.infoPrinter.printInfoAndIndent("- Checking swap service"):
            # swap service should only exist in /etc
            for td in ["/usr/lib/systemd/system", "/lib/systemd/system"]:
                if os.path.exists(td):
                    for sname in FmUtil.systemdFindAllSwapServicesInDirectory(td):
                        self.infoPrinter.printError("Swap service \"%s\" should not exist." % (os.path.join(td, sname)))

            if layout.name in ["bios-ext4", "efi-ext4", "efi-btrfs", "efi-bcache-btrfs", "efi-bcachefs"]:
                # only standard swap service should exist
                for sname in FmUtil.systemdFindAllSwapServicesInDirectory("/etc/systemd/system"):
                    if layout.dev_swap is not None and sname == FmUtil.path2SwapServiceName(layout.dev_swap):
                        continue
                    self.infoPrinter.printError("Swap service \"%s\" should not exist." % (os.path.join("/etc/systemd/system", sname)))

                # swap should be enabled
                if layout.dev_swap is not None:
                    serviceName = FmUtil.systemdFindSwapServiceInDirectory("/etc/systemd/system", layout.dev_swap)
                    if serviceName is not None:
                        if self.param.runMode == "normal":              # FIXME: FmUtil.systemdIsServiceEnabled should not rpc to systemd
                            if FmUtil.systemdIsServiceEnabled(serviceName):
                                pass
                            else:
                                self.infoPrinter.printError("Swap serivce is not enabled.")
                    else:
                        self.infoPrinter.printError("Swap service not found.")

        with self.infoPrinter.printInfoAndIndent("- Checking swappiness"):
            out = pathlib.Path("/proc/sys/vm/swappiness").read_text().rstrip("\n")
            if out not in ["0", "1"]:
                self.infoPrinter.printError("Swappiness should be 0 or 1.")

        return layout

    def _checkRootfsLayout(self, deepCheck):
        # general check
        obj = strict_fsh.RootFs()
        obj.check(deep_check=deepCheck, auto_fix=self.bAutoFix, error_callback=self.infoPrinter.printError)

        # addtional check: /usr/local should not exist
        if os.path.exists("/usr/local"):
            self.infoPrinter.printError("/usr/local should not exist.")

    def _checkPreMountRootfsLayout(self, layout):
        mRootfs = [m for m in layout.get_mount_entries() if m.mountpoint == "/"][0]
        with TmpMount(mRootfs.device, options=mRootfs.opts) as mp:
            obj = strict_fsh.PreMountRootFs(mp.mountpoint,
                                            mounted_boot=(layout.boot_mode == strict_hdds.StorageLayout.BOOT_MODE_EFI),
                                            mounted_etc=False,
                                            mounted_home=any([m.mountpoint == "/root" for m in layout.get_mount_entries()]),
                                            mounted_var=any([m.mountpoint.startswith("/var/") for m in layout.get_mount_entries()]))
            obj.check(auto_fix=self.bAutoFix, error_callback=self.infoPrinter.printError)

    def _checkCpuFreqDriver(self):
        # hwInfo = self.param.machineInfoGetter.hwInfo()

        # drv = None
        # if hwInfo.hwDict["cpu"]["vendor"] == "Intel":
        #     drv = "intel_p_state"
        # elif hwInfo.hwDict["cpu"]["vendor"] == "AMD":
        #     drv = "acpi_freq"
        # else:
        #     self.infoPrinter.printError("CPU vendor is %s, can not check cpu-freq driver.")
        #     return

        # flist = FmUtil.shellCall("find /sys/devices/system/cpu/cpufreq -name scaling_driver").split("\n")
        # flist = [x for x in flist if x != ""]
        # if len(flist) != hwInfo.hwDict["cpu"]["cores"]:
        #     self.infoPrinter.printError("Incorrent number of scaling_driver files (%d/%d) found in sysfs." % (hwInfo.hwDict["cpu"]["cores"], len(flist)))

        # for fullfn in flist:
        #     if pathlib.Path(fullfn).read_text() != drv + "\n":
        #         self.infoPrinter.printError("Invalid content in file \"%s\"." % (fullfn))

        pass

    def _checkHostsFile(self):
        """Check /etc/hosts"""

        content = ""
        content += "127.0.0.1 localhost\n"
        content += "::1 localhost\n"                    # selenium fails when "::1 localhost" exist in /etc/hosts ?
        if pathlib.Path("/etc/hosts").read_text() != content:
            if self.bAutoFix:
                with open("/etc/hosts", "w") as f:
                    f.write(content)
            else:
                self.infoPrinter.printError("File /etc/hosts has invalid content.")

    def _checkNsswitchFile(self):
        """Check /etc/nsswitch.conf"""
        pass

    def _checkPamCfgFiles(self):
        # FIXME: change to INSTALL_MASK?
        modBlackList = [
            "pam_group.so",         # so that uid/gid relationship is always clear
        ]

        # PAM-free system?
        if not os.path.exists("/etc/pam.d"):
            return

        for fn in os.listdir("/etc/pam.d"):
            fullfn = os.path.join("/etc/pam.d", fn)
            cfgDict = FmUtil.pamParseCfgFile(fullfn)

            # check module
            for modIntf, items in cfgDict.items():
                for ctrlFlag, modArgs in items:
                    if ctrlFlag == "include":
                        continue
                    mod = modArgs.split(" ")[0]
                    if not os.path.exists("/lib64/security/" + mod):
                        self.infoPrinter.printError("Non-exist module \"%s\" in PAM config file \"%s\"." % (mod, fullfn))
                    if mod in modBlackList:
                        self.infoPrinter.printError("Prohibited module \"%s\" in PAM config file \"%s\"." % (mod, fullfn))
                    if modIntf.replace("-", "") not in FmUtil.pamGetModuleTypesProvided(mod):
                        self.infoPrinter.printError("Module \"%s\" is not suitable for %s in PAM config file \"%s\"." % (mod, modIntf, fullfn))

            # check order
            # FIXME
            for items in cfgDict.values():
                ctrlFlagCur = None
                for ctrlFlag, modArgs in items:
                    if ctrlFlag == "include":
                        if not (ctrlFlagCur is None or ctrlFlagCur == "include"):
                            self.infoPrinter.printError("Inappropriate \"include\" control flag order in PAM config file \"%s\"." % (fullfn))
                    if ctrlFlag != "optional" and ctrlFlagCur == "optional":
                        self.infoPrinter.printError("Inappropriate \"optional\" control flag order in PAM config file \"%s\"." % (fullfn))
                    ctrlFlagCur = ctrlFlag

    def _checkEtcOnlyUserCreatedFiles(self):
        # the following directories have /usr/lib/* counterpart, so only user created files are allowed in them
        dirList = [
            "/etc/binfmt.d",
            "/etc/environment.d",
            "/etc/modprobe.d",
            "/etc/modules-load.d",
            "/etc/systemd/system",
            "/etc/systemd/user",
            "/etc/tmpfiles.d",
            "/etc/udev/hwdb.d",
            "/etc/udev/rules.d",
        ]

        fileSet = None
        for dn in dirList:
            if not os.path.exists(dn):
                continue
            for fullfn in glob.glob(os.path.join(dn, "*")):
                if fileSet is None:
                    fileSet = FmUtil.portageGetInstalledFileSet()
                if fullfn in fileSet:
                    self.infoPrinter.printError("\"%s\" should contain only user created files, but \"%s\" is not." % (dn, fullfn))

    def _checkEtcLmSensorsCfgFiles(self):
        fn = "/etc/modules-load.d/lm_sensors.conf"
        if not os.path.exists(fn):
            self.infoPrinter.printError("You should use \"sensors-detect\" command from package \"sys-apps/lm-sensors\" to generate \"%s\"." % (fn))

    def _checkEtcUdevRuleFiles(self):
        fileSet = None

        # check /etc/udev/hwdb.d
        hwdbDir = "/etc/udev/hwdb.d"
        if os.path.exists(hwdbDir):
            for fn, fullfn in FmUtil.listDirWithoutKeepFiles(hwdbDir):
                self.infoPrinter.printError("\"%s\" should be empty, so \"%s\" should not exist." % (hwdbDir, fullfn))

        # check /etc/udev/rules.d
        rulesDir = "/etc/udev/rules.d"
        if os.path.exists(rulesDir):
            for fn, fullfn in FmUtil.listDirWithoutKeepFiles(rulesDir):
                if fileSet is None:
                    fileSet = FmUtil.portageGetInstalledFileSet()
                if fullfn in fileSet:
                    self.infoPrinter.printError("\"%s\" should contain only user created files, but \"%s\" is not." % (rulesDir, fullfn))
                if not FmUtil.udevIsPureUaccessRuleFile(fullfn):
                    self.infoPrinter.printError("\"%s\" is not a pure uaccess udev rule file." % (fullfn))

    def _checkCcacheFilesAndDirectories(self):
        c = CcacheLocalService()
        if not c.is_enabled():
            return

        ccacheDir = "/var/cache/ccache"
        if c.get_ccache_dir() != ccacheDir:
            self.infoPrinter.printError("invalid ccache directory")

        s = os.stat(ccacheDir)
        if not stat.S_ISDIR(s.st_mode):
            self.infoPrinter.printError("\"%s\" is not a directory" % (ccacheDir))
        if s.st_mode != 0o40700:
            self.infoPrinter.printError("invalid mode for \"%s\"" % (ccacheDir))
        if s.st_uid != os.getuid():
            self.infoPrinter.printError("invalid owner for \"%s\"" % (ccacheDir))
        if s.st_gid != os.getgid():
            self.infoPrinter.printError("invalid group for \"%s\"" % (ccacheDir))

    def _checkServiceFiles(self):
        mustEnableServiceList = [
            "kmod-static-nodes.service",
            "kmod-no-static-nodes.service",
        ]
        mustEnableServiceList += [
            "bluetooth.service",            # userspace daemon for bluetooth hardware
            "cups.service",                 # multiplex daemon for printer
            "iio-sensor-proxy.service",     # multiplex daemon for iio-sensor
            "iwd.service",                  # userspace daemon for WiFi/802.1X hardware
        ]
        self.ftChrony.update_service_list(mustEnableServiceList)
        self.ftNetworkManager.update_service_list(mustEnableServiceList)

        for s in mustEnableServiceList:
            libFn = os.path.join("/lib/systemd/system", s)
            if not os.path.exists(libFn):
                continue
            if self.param.runMode == "normal":              # FIXME: FmUtil.systemdIsServiceEnabled should not rpc to systemd
                if not FmUtil.systemdIsServiceEnabled(s):
                    self.infoPrinter.printError("\"%s\" is not enabled." % (s))

    def _checkPortageCfg(self, bFullCheck=True):
        commonDir = os.path.join(FmConst.dataDir, "etc-common")

        cp = gstage4.HostInfo()

        ts = gstage4.TargetSettings()
        self.ftFixbug.update_target_settings(cp, ts)
        self.ftKernel.update_target_settings(cp, ts)
        self.ftPackageManager.update_target_settings(ts)
        self.ftServiceManager.update_target_settings(ts)
        self.ftAcceptAllLicenses.update_target_settings(ts)
        self.ftNoDeprecate.update_target_settings(ts)
        self.ftUsrMerge.update_target_settings(cp, ts)
        self.ftDeNeutral.update_target_settings(ts)
        self.ftUseCapability.update_target_settings(ts)
        self.ftUseGnomeKeyring.update_target_settings(ts)
        self.ftPreferGnu.update_target_settings(ts)
        self.ftPreferSystemComponent.update_target_settings(ts)
        self.ftPreferWayland.update_target_settings(cp, ts)
        self.ftPreferPipewire.update_target_settings(ts)
        self.ftPreferBlockDeviceUAccess.update_target_settings(cp, ts)
        self.ftNoVt.update_target_settings(cp, ts)
        self.ftDisableFstab.update_target_settings(cp, ts)
        for x in self.ftSupportAll:
            x.update_target_settings(ts)
        self.ftMemTest.update_target_settings(ts)
        self.ftChrony.update_target_settings(ts)
        self.ftNetworkManager.update_target_settings(ts)
        self.ftUseAllQemuTargets.update_target_settings(ts)
        self.ftNoPolkit.update_target_settings(ts)
        self.ftNoLogrotate.update_target_settings(ts)
        self.ftNoSudo.update_target_settings(ts)
        self.ftTailorBaselayout.update_target_settings(ts)
        self.ftTailorSystemd.update_target_settings(cp, ts)
        self.ftTailorShadow.update_target_settings(ts)
        self.ftTailorAvahi.update_target_settings(cp, ts)
        self.ftTailorEselect.update_target_settings(ts)
        self.ftTailorGit.update_target_settings(cp, ts)
        self.ftTailorWget.update_target_settings(cp, ts)
        self.ftTailorRsync.update_target_settings(cp, ts)
        self.ftTailorChrony.update_target_settings(cp, ts)
        self.ftUseGogMirror.update_target_settings(cp, ts)
        self.ftUseHbMirror.update_target_settings(cp, ts)
        self.ftUseHuggingFaceMirror.update_target_settings(cp, ts)
        self.ftSystemService.update_target_settings(cp, ts)
        self.ftFpemudOs.update_target_settings(ts)

        # FIXME
        ts.install_mask = [
            "/etc/default",                                         # they are not used since we use pkg-fpemud/fpemud-refsystem
            "/etc/cron.*",
            "/etc/xinetd.d",
            "/etc/grub.d",
            "/etc/kernel",
        ]

        # check /etc/portage
        if not os.path.isdir(FmConst.portageCfgDir):
            if self.bAutoFix:
                os.makedirs(FmConst.portageCfgDir, exist_ok=True)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.portageCfgDir))

        # check /var/lib/portage
        if not os.path.isdir(FmConst.portageDataDir):
            if self.bAutoFix:
                os.mkdir(FmConst.portageDataDir)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.portageDataDir))

        # check /var/cache/portage
        if not os.path.isdir(FmConst.portageCacheDir):
            if self.bAutoFix:
                os.makedirs(FmConst.portageCacheDir, exist_ok=True)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.portageCacheDir))

        # check /var/cache/portage/overlay-db
        if not os.path.isdir(FmConst.cloudOverlayDbDir):
            if self.bAutoFix:
                os.makedirs(FmConst.cloudOverlayDbDir, exist_ok=True)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.cloudOverlayDbDir))

        # check /var/cache/portage/laymanfiles
        if not os.path.isdir(FmConst.laymanfilesDir):
            if self.bAutoFix:
                os.makedirs(FmConst.laymanfilesDir, exist_ok=True)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.laymanfilesDir))

        # check /var/cache/portage/distfiles
        if not os.path.isdir(FmConst.distDir):
            if self.bAutoFix:
                os.makedirs(FmConst.distDir, exist_ok=True)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.distDir))

        # check /etc/portage/make.profile
        if not os.path.exists(FmConst.portageCfgMakeProfile):
            raise FmCheckException("%s must exist" % (FmConst.portageCfgMakeProfile))
        else:
            tlist = FmUtil.realPathSplit(os.path.realpath(FmConst.portageCfgMakeProfile))
            if not re.fullmatch("[0-9\\.]+", tlist[-1]):
                raise FmCheckException("%s must points to a vanilla profile (eg. default/linux/amd64/17.0)" % (FmConst.portageCfgMakeProfile))

        # check /etc/portage/make.conf
        if True:
            # check CHOST variable
            if FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "CHOST") != "":
                raise FmCheckException("variable CHOST should not exist in %s" % (FmConst.portageCfgMakeConf))

            # check/fix ACCEPT_LICENSE variable
            if FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "ACCEPT_LICENSE") != "*":
                if self.bAutoFix:
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "ACCEPT_LICENSE", "*")
                else:
                    raise FmCheckException("invalid value of variable ACCEPT_LICENSE in %s" % (FmConst.portageCfgMakeConf))

            # check/fix DISTDIR variable
            if FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "DISTDIR") != FmConst.distDir:
                if self.bAutoFix:
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "DISTDIR", FmConst.distDir)
                else:
                    raise FmCheckException("invalid value of variable DISTDIR in %s" % (FmConst.portageCfgMakeConf))

            # check/fix ACCEPT_KEYWORDS variable
            keywordList = ["~%s" % (x) for x in self.pkgwh.getKeywordList()]
            tlist = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "ACCEPT_KEYWORDS").split(" ")
            if set(tlist) != set(keywordList):
                if self.bAutoFix:
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "ACCEPT_KEYWORDS", " ".join(keywordList))
                else:
                    raise FmCheckException("invalid value of variable ACCEPT_KEYWORDS in %s" % (FmConst.portageCfgMakeConf))

            # check/fix EMERGE_DEFAULT_OPTS variable
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS")
            if re.search("--quiet-build\\b", value) is None:
                if self.bAutoFix:
                    value += " --quiet-build"
                    FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value.lstrip())
                else:
                    raise FmCheckException("variable EMERGE_DEFAULT_OPTS in %s should contain --quiet-build argument" % (FmConst.portageCfgMakeConf))
            value = FmUtil.getMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS")
            if True:
                m = re.search("--backtrack(=([0-9]+))?\\b", value)
                if m is None:
                    if self.bAutoFix:
                        value += " --backtrack=%d" % (30)
                        FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value.lstrip())
                    else:
                        raise FmCheckException("variable EMERGE_DEFAULT_OPTS in %s should contain --backtrack argument" % (FmConst.portageCfgMakeConf))
                elif m.group(2) is None or int(m.group(2)) < 30:
                    if self.bAutoFix:
                        value = value.replace(m.group(0), "--backtrack=%d" % (30))
                        FmUtil.setMakeConfVar(FmConst.portageCfgMakeConf, "EMERGE_DEFAULT_OPTS", value)
                    else:
                        raise FmCheckException("variable EMERGE_DEFAULT_OPTS in %s has an inappropriate --backtrack argument" % (FmConst.portageCfgMakeConf))

        # check /etc/portage/repos.conf directory
        self.__checkAndFixEtcDir(FmConst.portageCfgReposDir)

        # check /etc/portage/package.mask directory
        self.__checkAndFixEtcDir(FmConst.portageCfgMaskDir)
        if True:
            self.__initCheckAndFixEtcDirContent(FmConst.portageCfgMaskDir)

            # gstage4 files
            # FIXME: need to process self.ts.pkg_mask
            for fn, buf in ts.pkg_mask_files.items():
                self.__checkAndFixDirContentFile(FmConst.portageCfgMaskDir, fn, buf)

            # /etc/portage/package.mask/98-manual
            self.__checkAndFixEtcDirContentEmptyFile(FmConst.portageCfgMaskDir, "98-manual")

            # remove redundant files
            self.__endCheckAndFixEtcDirContent(FmConst.portageCfgMaskDir)

            # check package atom validity
            if bFullCheck:
                pass
                # porttree = portage.db[portage.root]["porttree"]
                # cpvAll = porttree.dbapi.cpv_all()
                # for fn in os.listdir(FmConst.portageCfgMaskDir):
                #     fullfn = os.path.join(FmConst.portageCfgMaskDir, fn)
                #     for pkgAtom in FmUtil.portageReadCfgMaskFile(fullfn):
                #         if len(porttree.dbapi.match(pkgAtom)) == 0:
                #             raise FmCheckException("invalid package atom \"%s\" in %s" % (pkgAtom, fullfn))

        # check /etc/portage/package.unmask directory
        self.__checkAndFixEtcDir(FmConst.portageCfgUnmaskDir)
        if True:
            self.__initCheckAndFixEtcDirContent(FmConst.portageCfgUnmaskDir)

            # /etc/portage/package.unmask/98-manual
            self.__checkAndFixEtcDirContentEmptyFile(FmConst.portageCfgUnmaskDir, "98-manual")

            # remove redundant files
            self.__endCheckAndFixEtcDirContent(FmConst.portageCfgUnmaskDir)

        # check /etc/portage/package.use directory
        self.__checkAndFixEtcDir(FmConst.portageCfgUseDir)
        if True:
            self.__initCheckAndFixEtcDirContent(FmConst.portageCfgUseDir)

            # standard files
            self.__checkAndFixEtcDirContentSymlink(FmConst.portageCfgUseDir, "?-base",
                                                   os.path.join(commonDir, "package.use.base"))
            self.__checkAndFixEtcDirContentSymlink(FmConst.portageCfgUseDir, "?-base_bugfix",
                                                   os.path.join(commonDir, "package.use.base_bugfix"))

            # gstage4 files
            # FIXME: need to process self.ts.pkg_use
            for fn, buf in ts.pkg_use_files.items():
                self.__checkAndFixDirContentFile(FmConst.portageCfgUseDir, fn, buf)

            # /etc/portage/package.use/98-autouse-manual
            self.__checkAndFixEtcDirContentEmptyFile(FmConst.portageCfgUseDir, "98-autouse-manual")

            # /etc/portage/package.use/99-autouse
            self.__checkAndFixEtcDirContentEmptyFile(FmConst.portageCfgUseDir, "99-autouse")
            fn = os.path.join(FmConst.portageCfgUseDir, "99-autouse")
            for pkgAtom, useList in FmUtil.portageParseCfgUseFile(pathlib.Path(fn).read_text()):
                pkgName = FmUtil.portageGetPkgNameFromPkgAtom(pkgAtom)
                if pkgName != pkgAtom:
                    raise FmCheckException("invalid package name \"%s\" in %s" % (pkgAtom, fn))
                for uf in useList:
                    if uf.startswith("-"):
                        raise FmCheckException("invalid USE flag \"%s\" for package \"%s\" in %s" % (uf, pkgAtom, fn))

            # remove redundant files
            self.__endCheckAndFixEtcDirContent(FmConst.portageCfgUseDir)

            # check use flag existence
            if bFullCheck:
                pass
                # porttree = portage.db[portage.root]["porttree"]
                # cpvAll = porttree.dbapi.cpv_all()
                # for fn in os.listdir(FmConst.portageCfgUseDir):
                #     fullfn = os.path.join(FmConst.portageCfgUseDir, fn)
                #     for pkgAtom, useList in FmUtil.portageReadCfgUseFile(fullfn):
                #         if useList[0].endswith(":"):
                #             # convert EXPAND_USE to normal use flags
                #             useList = [useList[0][:-1].lower() + "_" + x.lstrip("-") for x in useList[1:] if x != "-*"]
                #         else:
                #             useList = [x.lstrip("-") for x in useList]

                #         if pkgAtom == "*/*":
                #             for u in useList:
                #                 bFound = False
                #                 for cpv in cpvAll:
                #                     iuseList = porttree.dbapi.aux_get(cpv, ["IUSE"])[0].split()
                #                     iuseList = [x.lstrip("+") for x in iuseList]
                #                     if u in iuseList:
                #                         bFound = True
                #                         break
                #                 if bFound:
                #                     break
                #             if not bFound:
                #                 raise FmCheckException("invalid USE flag \"%s\" for \"%s\" in %s" % (u, pkgAtom, fullfn))
                #         else:
                #             cpvList = porttree.dbapi.match(pkgAtom)
                #             if len(cpvList) == 0:
                #                 raise FmCheckException("invalid package atom \"%s\" in %s" % (pkgAtom, fullfn))
                #             if FmUtil.portageIsSimplePkgAtom(pkgAtom):
                #                 cpvList = cpvList[-1:]                     # checks only the latest version for simple package atom (eg: media-video/smplayer)
                #             for cpv in cpvList:
                #                 iuseList = porttree.dbapi.aux_get(cpv, ["IUSE"])[0].split()
                #                 iuseList = [x.lstrip("+") for x in iuseList]
                #                 for u in useList:
                #                     if u not in iuseList:
                #                         print(iuseList)
                #                         raise FmCheckException("invalid USE flag \"%s\" for package atom \"%s\" in %s" % (u, pkgAtom, fullfn))

            # check use flag conflict
            if bFullCheck:
                pass

        # check /etc/portage/package.accept_keywords directory
        self.__checkAndFixEtcDir(FmConst.portageCfgAcceptKeywordsDir)
        if True:
            self.__initCheckAndFixEtcDirContent(FmConst.portageCfgAcceptKeywordsDir)

            self.__checkAndFixEtcDirContentSymlink(FmConst.portageCfgAcceptKeywordsDir, "?-base",
                                                   os.path.join(commonDir, "package.accept_keywords"))

            # /etc/portage/package.accept_keywords/99-autokeyword
            self.__checkAndFixEtcDirContentEmptyFile(FmConst.portageCfgAcceptKeywordsDir, "99-autokeyword")

            # remove redundant files
            self.__endCheckAndFixEtcDirContent(FmConst.portageCfgAcceptKeywordsDir)

        # check /etc/portage/package.license file
        if True:
            if len(ts.pkg_license) > 0:
                self.__checkAndFixEtcFile(FmConst.portageCfgLicFile, "".join(["%s %s\n" % (k, v) for k, v in ts.pkg_license.items()]))
            else:
                if os.path.exists(FmConst.portageCfgLicFile):
                    if not self.bAutoFix:
                        raise FmCheckException("\"%s\" should not exist" % (FmConst.portageCfgLicFile))
                    else:
                        os.unlink(FmConst.portageCfgLicFile)
            assert len(ts.pkg_license_files) == 0

        # check /etc/portage/package.env and /etc/portage/env directory
        self.__checkAndFixEtcDir(FmConst.portageCfgEnvDir)
        self.__checkAndFixEtcDir(FmConst.portageCfgEnvDataDir)
        if True:
            data = ts.install_mask_files.copy()
            assert "00-common" not in data and all([len(x) >= 1 for x in data.values()])
            if len(ts.install_mask) > 0:
                data["00-common"] = {
                    "*/*": ts.install_mask
                }

            innerFnDict = dict()
            self.__initCheckAndFixEtcDirContent(FmConst.portageCfgEnvDataDir)
            for file_name, obj in data.items():
                i = 1
                for pkgWildcard, installMaskList in obj.items():
                    if len(obj) > 1:
                        innerFn = "%s-%d.env" % (file_name, i)
                        i += 1
                    else:
                        innerFn = "%s.env" % (file_name)
                    self.__checkAndFixDirContentFile(FmConst.portageCfgEnvDataDir, innerFn, "".join(['INSTALL_MASK="${INSTALL_MASK} %s"\n' % (x) for x in installMaskList]))
                    innerFnDict[(file_name, pkgWildcard)] = innerFn
            self.__endCheckAndFixEtcDirContent(FmConst.portageCfgEnvDataDir)

            self.__initCheckAndFixEtcDirContent(FmConst.portageCfgEnvDir)
            for file_name, obj in data.items():
                self.__checkAndFixDirContentFile(FmConst.portageCfgEnvDir, file_name, "".join(['%s %s\n' % (x, innerFnDict[(file_name, x)]) for x in obj.keys()]))
            self.__endCheckAndFixEtcDirContent(FmConst.portageCfgEnvDir)

        # check /etc/portage/profile/use.mask file
        if True:
            fpath = os.path.join(FmConst.portageCfgDir, "profile", "use.mask")
            if len(ts.use_mask) > 0:
                os.makedirs(os.path.dirname(fpath), exist_ok=True)
                self.__checkAndFixEtcFile(fpath, "".join([x + "\n" for x in ts.use_mask]))
            else:
                if os.path.exists(fpath):
                    if not self.bAutoFix:
                        raise FmCheckException("\"%s\" should not exist" % (fpath))
                    else:
                        os.unlink(fpath)
                if os.listdir(os.path.dirname(fpath)) == 0:
                    if not self.bAutoFix:
                        raise FmCheckException("\"%s\" should not exist" % (os.path.dirname(fpath)))
                    else:
                        os.rmdir(os.path.dirname(fpath))

        # check /etc/portage/repo.postsync.d directory
        if True:
            if len(ts.repo_postsync_patch_directories) > 0:
                scriptFn = "10-" + os.path.basename(cp.repo_postsync_patch_script)
                scriptDirFn = scriptFn + ".d"

                os.makedirs(FmConst.portageCfgRepoPostsyncDir, exist_ok=True)
                self.__initCheckAndFixEtcDirContent(FmConst.portageCfgRepoPostsyncDir)
                self.__checkAndFixEtcDirContentSymlink(FmConst.portageCfgRepoPostsyncDir, scriptFn, cp.repo_postsync_patch_script)
                self.__checkAndFixEtcDirContentDir(FmConst.portageCfgRepoPostsyncDir, scriptDirFn)
                self.__endCheckAndFixEtcDirContent(FmConst.portageCfgRepoPostsyncDir)

                scriptDirFullfn = os.path.join(FmConst.portageCfgRepoPostsyncDir, scriptDirFn)
                self.__initCheckAndFixEtcDirContent(scriptDirFullfn)
                for fn in ts.repo_postsync_patch_directories:
                    self.__checkAndFixEtcDirContentSymlink(scriptDirFullfn, os.path.basename(fn), fn)
                self.__endCheckAndFixEtcDirContent(scriptDirFullfn)
            else:
                if os.path.exists(FmConst.portageCfgRepoPostsyncDir):
                    if not self.bAutoFix:
                        raise FmCheckException("\"%s\" should not exist" % (FmConst.portageCfgRepoPostsyncDir))
                    else:
                        shutil.rmtree(FmConst.portageCfgRepoPostsyncDir)

        # check dispatch-conf.conf
        if True:
            buf = ""
            with open(FmConst.cfgDispatchConf, "r") as f:
                buf = f.read()

            # check the existence of variable "archive-dir"
            m = re.search("^archive-dir=(.*)$", buf, re.M)
            if m is None:
                raise FmCheckException("no config item archive-dir in %s" % (FmConst.cfgDispatchConf))

            # check/fix value for variable "archive-dir"
            if m.group(1) != os.path.join("${EPREFIX}", FmConst.configArchiveDir):
                if self.bAutoFix:
                    newLine = "archive-dir=%s" % (os.path.join("${EPREFIX}", FmConst.configArchiveDir))
                    buf = buf.replace(m.group(0), newLine)
                    with open(FmConst.cfgDispatchConf, 'w') as f:
                        f.write(buf)
                else:
                    raise FmCheckException("invalid value of config item archive-dir in %s" % (FmConst.cfgDispatchConf))

        # check /etc/portage/cert.pem & /etc/porage/privkey.pem
        if not os.path.exists(FmConst.myCertFile) or not os.path.exists(FmConst.myPrivKeyFile):
            if self.bAutoFix:
                cert, key = FmUtil.genSelfSignedCertAndKey("-", 1024)
                FmUtil.dumpCertAndKey(cert, key, FmConst.myCertFile, FmConst.myPrivKeyFile)
            else:
                raise FmCheckException("\"%s\" or \"%s\" does not exist" % (FmConst.myCertFile, FmConst.myPrivKeyFile))

        # check /etc/portage/*-
        if bFullCheck:
            flist = glob.glob(os.path.join(FmConst.portageCfgDir, "*-"))
            if len(flist) > 0:
                if self.bAutoFix:
                    for fn in flist:
                        FmUtil.forceDelete(fn)
                else:
                    for fn in flist:
                        self.infoPrinter.printError("Redundant file \"%s\" exist." % (fn))

    def _checkBbkiCfg(self, bFullCheck=True):
        # check /etc/bbki
        if not os.path.isdir(FmConst.bbkiCfgDir):
            if self.bAutoFix:
                os.makedirs(FmConst.bbkiCfgDir, exist_ok=True)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (FmConst.bbkiCfgDir))

        # check /etc/bbki/bbki.kernel
        self.__checkAndFixEtcFile(FmConst.bbkiKernelFile, "linux\n")

        # check /etc/bbki/bbki.kernel_addon directory
        self.__checkAndFixEtcDir(FmConst.bbkiKernelAddonDir)
        if True:
            self.__initCheckAndFixEtcDirContent(FmConst.bbkiKernelAddonDir)

            # /etc/bbki/bbki.kernel_addon/10-base
            standardBuf = ""
            standardBuf += "pnp\n"
            standardBuf += "noatime_default\n"
            standardBuf += "linux_firmware\n"
            standardBuf += "wireless_regdb\n"
            self.__checkAndFixDirContentFile(FmConst.bbkiKernelAddonDir, "10-base", standardBuf)

            # /etc/bbki/bbki.kernel_addon/20-cpu
            standardBuf = ""
            if self.param.runMode in ["normal", "setup"]:
                cpu = FmUtil.hwcfgGetCpuComponent(self.machine)
                if cpu.get_vendor() == "intel":
                    standardBuf += "x86_32\n"
                    standardBuf += "x86_intel\n"
                elif cpu.get_vendor() == "amd":
                    standardBuf += "x86_32\n"
                    standardBuf += "x86_amd\n"
                    if "ryzen" in cpu.get_model():
                        standardBuf += "zenpower3\n"
                else:
                    assert False
            else:
                standardBuf += "x86_32\n"
                standardBuf += "x86_intel\n"
                standardBuf += "x86_amd\n"
            self.__checkAndFixDirContentFile(FmConst.bbkiKernelAddonDir, "20-cpu", standardBuf)

            # /etc/bbki/bbki.kernel_addon/20-bluetooth
            # standardBuf = ""
            # if True:
            #     standardBuf += "rtl8761\n"
            # self.__checkAndFixDirContentFile(FmConst.bbkiKernelAddonDir, "20-bluetooth", standardBuf)

            # /etc/bbki/bbki.kernel_addon/30-can-be-virtual-machine
            standardBuf = ""
            if True:
                standardBuf += "vm_as_guest\n"
                # standardBuf += "virtualbox-modules\n"
            self.__checkAndFixDirContentFile(FmConst.bbkiKernelAddonDir, "30-can-be-virtual-machine", standardBuf)

            # /etc/bbki/bbki.kernel_addon/30-desktop
            standardBuf = ""
            if True:
                standardBuf += "iwd\n"
                standardBuf += "vhba_module\n"
                standardBuf += "vm_as_host\n"
                standardBuf += "desktop_functions\n"
                standardBuf += "xone\n"
            self.__checkAndFixDirContentFile(FmConst.bbkiKernelAddonDir, "30-desktop", standardBuf)

            # remove redundant files
            self.__endCheckAndFixEtcDirContent(FmConst.bbkiKernelAddonDir)

        # check /etc/bbki/bbki.mask directory
        self.__checkAndFixEtcDir(FmConst.bbkiMaskDir)
        if True:
            self.__initCheckAndFixEtcDirContent(FmConst.bbkiMaskDir)

            # standard files
            standardBuf = ""
            self.__checkAndFixDirContentFile(FmConst.bbkiMaskDir, "10-not_adapted", standardBuf)

            # remove redundant files
            self.__endCheckAndFixEtcDirContent(FmConst.bbkiMaskDir)

        # check /etc/bbki/*-
        if bFullCheck:
            flist = glob.glob(os.path.join(FmConst.bbkiCfgDir, "*-"))
            if len(flist) > 0:
                if self.bAutoFix:
                    for fn in flist:
                        FmUtil.forceDelete(fn)
                else:
                    for fn in flist:
                        self.infoPrinter.printError("Redundant file \"%s\" exist." % (fn))

    def _checkRepositories(self, bFullCheck=True):
        """Check repositories"""

        # all repositories should exist
        for repoName in self.pkgwh.repoman.getRepositoryList():
            if not self.pkgwh.repoman.isRepoExist(repoName):
                if self.bAutoFix:
                    self.pkgwh.repoman.createRepository(repoName)
                else:
                    raise FmCheckException("repository \"%s\" does not exist" % (repoName))

        # check all repositories
        for repoName in self.pkgwh.repoman.getRepositoryList():
            # FIXME: this function throws exception directly, there should be a way to auto fix it
            try:
                self.pkgwh.repoman.checkRepository(repoName, self.bAutoFix)
            except RepositoryCheckError as e:
                raise FmCheckException(e.message)

        # there should be no same ebuild directory between repositories
        if bFullCheck:
            infoDict = dict()
            for repoName in self.pkgwh.repoman.getRepositoryList():
                repoDir = self.pkgwh.repoman.getRepoDir(repoName)
                infoDict[repoName] = set(FmUtil.repoGetEbuildDirList(repoDir))

            tlist = list(infoDict.items())
            for i in range(0, len(tlist)):
                for j in range(i + 1, len(tlist)):
                    k, v = tlist[i]
                    k2, v2 = tlist[j]
                    for vi in list(v & v2):
                        self.infoPrinter.printError("Repository \"%s\" and \"%s\" has same package \"%s\"" % (k, k2, vi))

    def _checkOverlays(self, bCheckContent, bFullCheck=True):
        """Check overlays"""

        # check all overlays
        for overlayName in self.pkgwh.layman.getOverlayList():
            try:
                self.pkgwh.layman.checkOverlay(overlayName, bCheckContent, self.bAutoFix)
            except OverlayCheckError as e:
                raise FmCheckException(e.message)

        # basic check stops here
        if not bFullCheck:
            return

        overlayDb = CloudOverlayDb()
        if not overlayDb.isUpdateComplete():
            if self.bAutoFix:
                overlayDb.update()
            else:
                raise FmCheckException("overlay database is not updated")

        for overlayName in self.pkgwh.layman.getOverlayList():
            oDir = self.pkgwh.layman.getOverlayDir(overlayName)

            # 1. compare overlay vcs-type and name with cloud database, use cache only
            if overlayDb.hasOverlay(overlayName):
                ret = overlayDb.getOverlayVcsTypeAndUrl(overlayName)
                if ret != self.pkgwh.layman.getOverlayVcsTypeAndUrl(overlayName):
                    if self.bAutoFix:
                        self.pkgwh.layman.modifyOverlayVcsTypeAndUrl(overlayName, ret[0], ret[1])
                    else:
                        self.infoPrinter.printError("Overlay \"%s\" should have VCS type \"%s\" and URL \"%s\", same with the cloud overlay database." % (overlayName, ret[0], ret[1]))

            # 2. there should be no same ebuild directory between repository and overlay
            if True:
                infoDict = dict()
                for repoName in self.pkgwh.repoman.getRepositoryList():
                    repoDir = self.pkgwh.repoman.getRepoDir(repoName)
                    infoDict[repoName] = set(FmUtil.repoGetEbuildDirList(repoDir))

                oDirInfo = set(FmUtil.repoGetEbuildDirList(oDir))
                for k, v in infoDict.items():
                    for vi in list(v & oDirInfo):
                        if self.bAutoFix and self.pkgwh.layman.getOverlayType(overlayName) in ["trusted", "transient"]:
                            FmUtil.repoRemovePackageAndCategory(oDir, vi)
                        else:
                            self.infoPrinter.printError("Repository \"%s\" and overlay \"%s\" has same package \"%s\"." % (k, overlayName, vi))

            # 3. transient overlay must has at least one enabled package
            #    this should be after check 2 since check 2 may auto remove package from overlay
            if self.pkgwh.layman.getOverlayType(overlayName) == "transient":
                if len(FmUtil.repoGetEbuildDirList(oDir)) == 0:
                    if self.bAutoFix:
                        self.pkgwh.layman.removeOverlay(overlayName)
                        continue
                    else:
                        self.infoPrinter.printError("Overlay \"%s\" has no enabled package." % (overlayName))

            # 4. overlays should not have same repo_name
            if True:
                overlayRepoName = self.pkgwh.layman.getOverlayMetadata(overlayName, "repo-name")
                for repoName in self.pkgwh.repoman.getRepositoryList():
                    if self.pkgwh.repoman.getRepoMetadata(repoName, "repo-name") == overlayRepoName:
                        self.infoPrinter.printError("Repository \"%s\" and overlay \"%s\" has same repo_name." % (repoName, overlayName))
                for oname2 in self.pkgwh.layman.getOverlayList():
                    if overlayName == oname2:
                        continue
                    if self.pkgwh.layman.getOverlayMetadata(oname2, "repo-name") == overlayRepoName:
                        self.infoPrinter.printError("Overlay \"%s\" and \"%s\" has same repo_name." % (oname2, overlayName))

#            # there should be no same set files between overlays
#            if True:
#                infoDict = dict()
#                for oname2 in self.pkgwh.layman.getOverlayList():
#                    oSetDir = os.path.join(self.pkgwh.layman.getOverlayFilesDir(oname2), "set")
#                    infoDict[oname2] = set(os.listdir(oSetDir)) if os.path.exists(oSetDir) else set()
#                for oname2 in self.pkgwh.layman.getOverlayList():
#                    if overlayName == oname2:
#                        continue
#                    vi = list(infoDict[overlayName] & infoDict[oname2])
#                    if len(vi) == 0:
#                        continue
#                    for f in vi:
#                        self.infoPrinter.printError("Overlay \"%s\" and \"%s\" has same set file \"%s\"" % (overlayName, oname2, f))
#                    for f in vi:
#                        fname1 = os.path.join(self.pkgwh.layman.getOverlayFilesDir(k), "set", f)
#                        fname2 = os.path.join(self.pkgwh.layman.getOverlayFilesDir(k2), "set", f)
#                        if not FmUtil.fileHasSameContent(fname1, fname2):
#                            raise FmCheckException("overlay \"%s\" and \"%s\" has same set file \"%s\"" % (k, k2, f))

    def _checkRedundantRepositoryAndOverlay(self):
        tlist = []
        tlist += glob.glob(os.path.join(FmConst.portageDataDir, "repo-*"))
        tlist += glob.glob(os.path.join(FmConst.portageDataDir, "overlay-*"))

        # check /etc/portage/repos.conf directory
        fileList = []
        for repoName in self.pkgwh.repoman.getRepositoryList():
            fileList.append(self.pkgwh.repoman.getRepoCfgReposFile(repoName))
        for overlayName in self.pkgwh.layman.getOverlayList():
            fileList.append(self.pkgwh.layman.getOverlayCfgReposFile(overlayName))
        for fn in os.listdir(FmConst.portageCfgReposDir):
            fullfn = os.path.join(FmConst.portageCfgReposDir, fn)
            if fullfn not in fileList:
                if self.bAutoFix:
                    os.remove(fullfn)
                else:
                    self.infoPrinter.printError("Redundant repository configuration file \"%s\" exist." % (fullfn))

        # find un-referenced directory in /var/lib/portage/repo-* & /var/lib/portage/overlay-*
        redundantList = []
        for fullfn in tlist:
            fn = os.path.basename(fullfn)
            if not os.path.exists(os.path.join(FmConst.portageCfgReposDir, "%s.conf" % (fn))):
                if self.bAutoFix:
                    FmUtil.forceDelete(fullfn)
                else:
                    redundantList.append(fullfn)
                    self.infoPrinter.printError("Redundant directory \"%s\" found." % (fullfn))

        # find un-referenced directory in /var/cache/portage/laymanfiles/*
        for fn in os.listdir(FmConst.laymanfilesDir):
            fullfn = os.path.join(FmConst.laymanfilesDir, fn)
            libFullfn = os.path.join(FmConst.portageDataDir, "overlay-%s" % (fn))
            if not os.path.exists(libFullfn) or libFullfn in redundantList:
                if self.bAutoFix:
                    FmUtil.forceDelete(fullfn)
                else:
                    self.infoPrinter.printError("Redundant directory \"%s\" found." % (fullfn))

    def _checkNews(self):
        # check unread news
        if FmUtil.cmdCall("eselect", "news", "count") != "0":
            if self.bAutoFix:
                FmUtil.cmdCallIgnoreResult("eselect", "news", "read", "all")
            else:
                self.infoPrinter.printError("There are unread portage news items, please use \"eselect news read all\".")

    def _checkPortagePkgwhCfg(self):
        # /etc/portage/package.use/30-hardware
        # /etc/portage/package.use/90-python-targets
        # /etc/portage/package.use/91-ruby-targets
        if self.bAutoFix:
            self.pkgwh.refreshHardwareUseFlags(self.machine)
            self.pkgwh.refreshTargetUseFlags()
        else:
            self.pkgwh.checkHardwareUseFlags(self.machine)
            self.pkgwh.checkTargetUseFlags()

        # /etc/portage/package.use/97-linguas
        # FIXME: support syncupd
        if self.bAutoFix:
            self.pkgwh.refreshLinguasUseFlags()
        else:
            self.pkgwh.checkLinguasUseFlags()

    def _checkWorldFile(self):
        realWorldFile = os.path.join(FmConst.portageDataDir, "world")

        worldSet = set()
        self.ftPackageManager.update_world_set(worldSet)
        self.ftServiceManager.update_world_set(worldSet)
        self.ftChrony.update_world_set(worldSet)
        self.ftNetworkManager.update_world_set(worldSet)

        realWorldSet = set()
        for line in pathlib.Path(realWorldFile).read_text().split("\n"):
            line = line.strip()
            if line == "":
                continue
            if not FmUtil.portageIsPkgInstallable(line):
                self.infoPrinter.printError("Uninstallable package \"%s\" in \"%s\"." % (line, realWorldFile))
            realWorldSet.add(line)

        for pkg in worldSet:
            if pkg not in realWorldSet:
                self.infoPrinter.printError("Package \"%s\" not in \"%s\"." % (pkg, realWorldFile))

    def _checkUsersAndGroups(self):
        # make sure passwd/group/shadow are tidy
        if self.bAutoFix:
            with strict_pgs.PasswdGroupShadow(readOnly=False, msrc="fpemud-os") as pgs:
                pass

        # do checks
        with strict_pgs.PasswdGroupShadow(msrc="fpemud-os") as pgs:
            pgs.verify()

            for uname in pgs.getNormalUserList():
                homeDir = pwd.getpwnam(uname).pw_dir
                if not os.path.isdir(homeDir):
                    self.infoPrinter.printError("Normal user %s has no home directory." % (uname))
                # other properties of home direcotry is checked in self._checkRootfsLayout()

            for uname in pgs.getSystemUserList():
                if uname == "root":
                    homeDir = pwd.getpwnam(uname).pw_dir
                    if homeDir != "/root":
                        self.infoPrinter.printError("System user %s has invalid home directory \"%s\"." % (uname, homeDir))
                    shell = pwd.getpwnam(uname).pw_shell
                    if shell != "/bin/sh":
                        self.infoPrinter.printError("System user %s has invalid shell \"%s\"." % (uname, shell))
                elif uname == "nobody":
                    homeDir = pwd.getpwnam(uname).pw_dir
                    if homeDir != "/var/empty":
                        self.infoPrinter.printError("System user %s has invalid home directory \"%s\"." % (uname, homeDir))
                else:
                    if pwd.getpwnam(uname).pw_dir != "/dev/null":
                        self.infoPrinter.printError("System user %s should not have home directory." % (uname))

            if len(pgs.getRedundantUserList()) > 0:
                self.infoPrinter.printError("There should be no redundant users.")
            if len(pgs.getRedundantGroupList()) > 0:
                self.infoPrinter.printError("There should be no redundant groups.")

    def _checkSystemLocale(self):
        """Check system locale configuration"""

        fn = "/etc/locale.conf"
        content = "LANG=\"C.utf8\""     # we don't accept LANGUAGE and LC_* variables

        # check if /etc/locale.conf exists
        if not os.path.exists(fn):
            if not self.bAutoFix:
                self.infoPrinter.printError("Locale is not configured.")
            else:
                with open(fn, "w") as f:
                    f.write(content + "\n")
            return

        # check if content of /etc/locale.conf is correct
        lines = FmUtil.readListFile(fn)
        if len(lines) != 1 or lines[0] != content:
            if not self.bAutoFix:
                self.infoPrinter.printError("System locale should be configured as \"C.utf8\".")
            else:
                with open(fn, "w") as f:
                    f.write(content + "\n")
            return

    def _checkSystemServices(self):
        # all enabled services should be runnning
        # FIXME: not that simple
        if False:
            for s in FmUtil.systemdGetAllServicesEnabled():
                print(s)
                if not FmUtil.systemdIsUnitRunning(s):
                    self.infoPrinter.printError("Service \"%s\" is enabled but not running.")

        # default LimitNOFILE is 1024:524288 (for soft and hard limit)
        # ideally it should be infinity:infinity
        # we make it 524288:524288 currently
        cfg = configparser.ConfigParser()
        cfg.read("/etc/systemd/system.conf")
        if not cfg.has_option("Manager", "DefaultLimitNOFILE") or cfg.get("Manager", "DefaultLimitNOFILE") != "524288:524288":
            self.infoPrinter.printError("DefaultLimitNOFILE in /etc/systemd/system.conf should be set to 524288.")

        # check limit in-effect for all system services
        pass

    def _checkSystemTime(self):
        # check timezone configuration
        while True:
            if not os.path.exists("/etc/timezone") or not os.path.exists("/etc/localtime"):
                self.infoPrinter.printError("Timezone is not properly configured.")
                break
            tz = None
            with open("/etc/timezone", "r") as f:
                tz = os.path.join("/usr/share/zoneinfo", f.read().rstrip("\n"))
            if not os.path.exists(tz):
                self.infoPrinter.printError("Timezone is not properly configured.")
                break
            if not filecmp.cmp("/etc/localtime", tz):
                self.infoPrinter.printError("Timezone is not properly configured.")
                break
            break

        # check system time
        try:
            for i in range(0, 4):
                try:
                    nc = ntplib.NTPClient()
                    ret = nc.request("%d.pool.ntp.org" % (i))
                    if abs(ret.offset) > 1.0:
                        # we tolerant an offset of 1 seconds
                        self.infoPrinter.printError("System time is incorrect. Maybe you need network time synchronization?")
                    break
                except:
                    if i == 3:
                        raise
        except Exception as e:
            self.infoPrinter.printError("Error occured when checking system time, %s." % (str(e)))

    def _checkUserLinger(self):
        fn = "/var/lib/systemd/linger"
        if os.path.exists(fn) and len(os.listdir(fn)):
            self.infoPrinter.printError("\"%s\" should be empty, we don't use logind user linger function." % (fn))

    def _checkNoKmodStaticNodes(self):
        # we don't use kmod-static-nodes, it's complicate
        # we auto load kernel modules with static node on system boot

        fn = "/run/udev/static_node-tags"
        if os.path.exists(fn):
            self.infoPrinter.printError("\"%s\" should not exist." % (fn))

    def _checkTmpFiles(self):
        # we don't use runtime tmpfiles configuration, it's too complex
        fn = "/run/tmpfiles.d"
        if os.path.exists(fn):
            self.infoPrinter.printError("\"%s\" should not exist." % (fn))

        # tmpfiles can only be used for limited scopes
        prefixList = ["/var/cache", "/var/db", "/var/lib", "/var/log", "/var/spool"]
        for dirpath in ["/usr/lib/tmpfiles.d", "/etc/tmpfiles.d"]:
            if os.path.isdir(dirpath):
                for fullfn in glob.glob(os.path.join(dirpath, "*.conf")):
                    for line in pathlib.Path(fullfn).read_text().split("\n"):
                        line = line.strip()
                        if line != "" and not line.startswith("#"):
                            line = re.search(r"\S+\s+(\S+)(\s+|$)", line).group(1)
                            if not any([line.startswith(x + "/") for x in prefixList]):
                                self.infoPrinter.printError("Path \"%s\" is disallowed in \"%s\"." % (line, fullfn))

    def _checkSysUsers(self):
        # we don't use runtime sysusers configuration, it's too complex
        fn = "/run/sysusers.d"
        if os.path.exists(fn):
            self.infoPrinter.printError("\"%s\" should not exist." % (fn))

    def _checkEnvironmentVariables(self):
        ps = procfs.pidstats()

        def __checkValue(varName, value):
            if envDict.get(varName) != value:
                self.infoPrinter.printError("Environment variable %s for process %d is invalid" % (varName, pid))

        def __checkExist(varName):
            if varName not in envDict:
                self.infoPrinter.printError("Environment variable %s for process %d must exist" % (varName, pid))

        for pid, v in ps.processes.items():
            # ignore kernel threads
            if "PF_KTHREAD" in v["stat"].process_flags():
                continue

            # ignore user process that are started by kernel (not started by init), for example bpfilter_umh
            if pid != 1:
                final_ppid = pid
                while ps.processes[final_ppid]["stat"]["ppid"] != 0:
                    final_ppid = ps.processes[final_ppid]["stat"]["ppid"]
                if final_ppid != 1:
                    continue

            # procfs module would raise exception when garbage is in /proc/X/environ (maybe caused by memory corruption)
            # we do this check to prevent it
            if b'=' not in pathlib.Path("/proc/%d/environ" % (pid)).read_bytes():
                continue

            eff_pid = pid
            if pid != v["status"]["Tgid"]:
                eff_pid = v["status"]["Tgid"]

            envDict = v["environ"]
            if eff_pid == 1:
                __checkValue("HOME", "/")
                __checkExist("TERM")
            else:
                __checkExist("PATH")
                __checkExist("LANG")

    def _checkPkgConfig(self):
        # we don't need pkg-config?
        if not FmUtil.cmdCallTestSuccess("pkg-config", "--version"):
            return

        for item in FmUtil.shellCall("pkg-config --list-package-names").split("\n"):
            if not FmUtil.cmdCallTestSuccess("pkg-config", "--cflags", "--libs", item):
                self.infoPrinter.printError("Invalid build dependency for pkg-config package %s." % (item))

    def _checkBarkspider(self):
        # barkspider is not installed? emm, barkspider is only needed for bad network
        try:
            import barkspider
        except ModuleNotFoundError:
            return

        needRobustifyList = []

        # check, record if we will do auto-fix
        ctx = barkspider.SystemContext()
        for app_name in ctx.get_app_names(installed_only=True):
            app_stat, msg, last_update_time = ctx.get_app_info(app_name)
            if app_stat != barkspider.AppStat.FULLY_ROBUSTIFIED:
                if self.bAutoFix:
                    needRobustifyList.append(app_name)
                else:
                    self.infoPrinter.printError("Application %s is not fully robustified by barkspider." % (app_name))

        if len(needRobustifyList) > 0:
            # auto-fix
            ctx.robustify_app_config(needRobustifyList)

            # re-check after auto-fix
            for app_name in needRobustifyList:
                app_stat, msg, last_update_time = ctx.get_app_info(app_name)
                if app_stat != barkspider.AppStat.FULLY_ROBUSTIFIED:
                    self.infoPrinter.printError("Application %s is not fully robustified by barkspider." % (app_name))

    def _checkPackageContentFile(self, pkgNameVer):
        contf = os.path.join(FmConst.portageDbDir, pkgNameVer, "CONTENTS_2")
        if not os.path.exists(contf):
            if self.bAutoFix:
                PkgMerger().reInstallPkg(pkgNameVer)
                if not os.path.exists(contf):
                    self.infoPrinter.printError("Content file %s is missing, auto-fix failed." % (contf))
            else:
                self.infoPrinter.printError("Content file %s is missing." % (contf))

    def _checkPackageFileScope(self, pkgNameVer):
        # there're some directories and files I think should not belong to any package, but others don't think so...
        wildcards = []
        if True:
            obj = strict_fsh.RootFs()
            wilecards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_SYSTEM_BOOT))
            wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_SYSTEM_DATA))
            wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_SYSTEM_CACHE))
            wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_USER))
            wildcards = strict_fsh.merge_wildcards(wildcards, obj.get_wildcards(wildcards_flag=strict_fsh.WILDCARDS_RUNTIME))

        # get file list for this package
        cmdStr = r"cat /var/db/pkg/%s/CONTENTS " % (pkgNameVer)
        cmdStr += r'| sed -e "s:^obj \(.*\) [[:xdigit:]]\+ [[:digit:]]\+$:\1:" '
        cmdStr += r'| sed -e "s:^sym \(.*\) -> .* .*$:\1:" '
        cmdStr += r'| sed -e "s:^dir \(.*\)$:\1:" '
        ret = FmUtil.shellCall(cmdStr).split("\n")

        # check
        for fn in strict_fsh.wildcards_filter(ret, wilecards):
            self.infoPrinter.printError("\"%s\" should not be installed by package manager. (add to \"/usr/lib/tmpfiles.d/*.conf\"?)" % (fn))

    def _checkPackageMd5(self, pkgNameVer):
        itemList = []

        # get item list from CONTENTS_2 file
        if True:
            contf = os.path.join(FmConst.portageDbDir, pkgNameVer, "CONTENTS_2")
            if not os.path.exists(contf):
                # FIXME
                self.infoPrinter.printError("CONTENTS_2 file for %s is missing." % (pkgNameVer))
                return
            itemList = FmUtil.portageParseVarDbPkgContentFile(contf)

        # filter extra files
        if True:
            wildcards = FmUtil.repoGetPkgExtraFilesWildcards(FmConst.portageDbDir, pkgNameVer)
            wildcards = strict_fsh.merge_wildcards(wildcards, ["+ /etc/***"])
            itemList = [x for x in itemList if not strict_fsh.wildcards_match(x[1], wildcards)]

        # check md5
        for item in itemList:
            if item[0] == "dir":
                if not os.path.exists(item[1]):
                    self.infoPrinter.printError("Directory %s is missing." % (item[1]))
                else:
                    s = os.stat(item[1])
                    if s.st_uid != item[3]:
                        self.infoPrinter.printError("Directory %s failes for uid verification." % (item[1]))
                    if s.st_gid != item[4]:
                        self.infoPrinter.printError("Directory %s failes for gid verification." % (item[1]))
            elif item[0] == "obj":
                if not os.path.exists(item[1]):
                    self.infoPrinter.printError("File %s is missing" % (item[1]))
                else:
                    if not FmUtil.verifyFileMd5(item[1], item[2]):
                        self.infoPrinter.printError("File %s fails for MD5 verification." % (item[1]))
                    s = os.stat(item[1])
                    if s.st_mode != item[3]:
                        self.infoPrinter.printError("File %s failes for permission verification." % (item[1]))
                    if s.st_uid != item[4]:
                        self.infoPrinter.printError("File %s failes for uid verification." % (item[1]))
                    if s.st_gid != item[5]:
                        self.infoPrinter.printError("File %s failes for gid verification." % (item[1]))
            elif item[0] == "sym":
                if not os.path.islink(item[1]):
                    self.infoPrinter.printError("Symlink %s is missing." % (item[1]))
                else:
                    if os.readlink(item[1]) != item[2]:
                        self.infoPrinter.printError("Symlink %s fails for target verification." % (item[1]))
                    if not os.path.exists(item[1]):
                        self.infoPrinter.printError("Symlink %s is broken." % (item[1]))
                    else:
                        s = os.stat(item[1])
                        if s.st_uid != item[3]:
                            self.infoPrinter.printError("Symlink %s failes for uid verification." % (item[1]))
                        if s.st_gid != item[4]:
                            self.infoPrinter.printError("Symlink %s failes for gid verification." % (item[1]))
            else:
                assert False

    def _checkPkgByScript(self, pkgNameVer):
        pass
        # e2dir = Ebuild2Dir()
        # fbasename = FmUtil.portageGetPkgNameFromPkgAtom(pkgNameVer)
        # if e2dir.hasPkgCheckScript(fbasename):
        #     try:
        #         e2dir.execPkgCheckScript(fbasename)
        #     except Ebuild2CheckError as e:
        #         self.infoPrinter.printError(e.message)

    def __checkAndFixEtcDir(self, etcDir):
        if not os.path.exists(etcDir):
            if self.bAutoFix:
                os.mkdir(etcDir)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (etcDir))
        elif not os.path.isdir(etcDir):
            if self.bAutoFix:
                etcDir2 = etcDir + ".2"
                os.mkdir(etcDir2)
                os.rename(etcDir, os.path.join(etcDir2, self.__portageGetUnknownFilename(etcDir2)))
                os.rename(etcDir2, etcDir)
            else:
                raise FmCheckException("\"%s\" is not a directory" % (etcDir))

    def __checkAndFixEtcFile(self, filename, content):
        if os.path.exists(filename):
            with open(filename, "r") as f:
                if f.read() == content:
                    return
                else:
                    if not self.bAutoFix:
                        raise FmCheckException("\"%s\" has invalid content" % (filename))
        else:
            if not self.bAutoFix:
                raise FmCheckException("\"%s\" does not exist" % (filename))

        with open(filename, "w") as f:
            f.write(content)

    def __checkAndFixEtcSymlink(self, filename, target):
        if os.path.islink(filename) and os.readlink(filename) == target:
            return

        if not self.bAutoFix:
            raise FmCheckException("\"%s\" is an invalid symlink" % (filename))
        else:
            FmUtil.forceSymlink(target, filename)

    def __initCheckAndFixEtcDirContent(self, etcDir):
        self._etcDir = etcDir
        self._etcDirContentIndex = 1
        self._etcDirContentFileList = []

    def __checkAndFixEtcDirContentSymlink(self, etcDir, linkName, target):
        assert etcDir == self._etcDir
        assert os.path.exists(target)

        if "?" in linkName:
            linkName = linkName.replace("?", "%02d" % (self._etcDirContentIndex))
            self._etcDirContentIndex += 1

        linkFile = os.path.join(self._etcDir, linkName)

        # <linkFile> does not exist, fix: create the symlink
        if not os.path.lexists(linkFile):
            if self.bAutoFix:
                os.symlink(target, linkFile)
            else:
                raise FmCheckException("\"%s\" must be a symlink to \"%s\"" % (linkFile, target))

        # <linkFile> is not a symlink, fix: keep the original file, create the symlink
        if not os.path.islink(linkFile):
            if self.bAutoFix:
                os.rename(linkFile, os.path.join(self._etcDir, self.__portageGetUnknownFilename(self._etcDir)))
                os.symlink(target, linkFile)
            else:
                raise FmCheckException("\"%s\" must be a symlink to \"%s\"" % (linkFile, target))

        # <linkFile> is wrong, fix: re-create the symlink
        if os.readlink(linkFile) != target:
            if self.bAutoFix:
                FmUtil.forceSymlink(target, linkFile)
            else:
                raise FmCheckException("\"%s\" must be a symlink to \"%s\"" % (linkFile, target))

        self._etcDirContentFileList.append(linkFile)

    def __checkAndFixDirContentFile(self, etcDir, fileName, content):
        assert etcDir == self._etcDir

        if "?" in fileName:
            fileName = fileName.replace("?", "%02d" % (self._etcDirContentIndex))
            self._etcDirContentIndex += 1

        fullfn = os.path.join(self._etcDir, fileName)

        if os.path.exists(fullfn):
            with open(fullfn, "r") as f:
                if f.read() == content:
                    self._etcDirContentFileList.append(fullfn)
                    return
                else:
                    if not self.bAutoFix:
                        raise FmCheckException("\"%s\" has invalid content" % (fullfn))
        else:
            if not self.bAutoFix:
                raise FmCheckException("\"%s\" does not exist" % (fullfn))

        with open(fullfn, "w") as f:
            f.write(content)

        self._etcDirContentFileList.append(fullfn)

    def __checkAndFixEtcDirContentEmptyFile(self, etcDir, fileName):
        assert etcDir == self._etcDir

        if "?" in fileName:
            fileName = fileName.replace("?", "%02d" % (self._etcDirContentIndex))
            self._etcDirContentIndex += 1

        fullfn = os.path.join(self._etcDir, fileName)
        if not os.path.exists(fullfn):
            if self.bAutoFix:
                FmUtil.touchFile(fullfn)
            else:
                raise FmCheckException("\"%s\" does not exist" % (fullfn))

        self._etcDirContentFileList.append(fullfn)

    def __checkAndFixEtcDirContentDir(self, etcDir, dirName):
        assert etcDir == self._etcDir

        if "?" in dirName:
            dirName = dirName.replace("?", "%02d" % (self._etcDirContentIndex))
            self._etcDirContentIndex += 1

        fullfn = os.path.join(self._etcDir, dirName)
        if not os.path.exists(fullfn):
            if self.bAutoFix:
                os.mkdir(fullfn)
            else:
                raise FmCheckException("\"%s\" does not exist" % (fullfn))

        self._etcDirContentFileList.append(fullfn)

    def __endCheckAndFixEtcDirContent(self, etcDir):
        assert etcDir == self._etcDir

        if self.bAutoFix:
            for fn in os.listdir(self._etcDir):
                fullfn = os.path.join(self._etcDir, fn)
                if os.path.islink(fullfn) and fullfn not in self._etcDirContentFileList:                               # remove symlinks
                    os.unlink(fullfn)
                elif os.path.isfile(fullfn) and fn.startswith("10-") and fullfn not in self._etcDirContentFileList:    # remove redundant "10-*" files
                    os.unlink(fullfn)

        del self._etcDirContentFileList
        del self._etcDirContentIndex
        del self._etcDir

    def __portageGetUnknownFilename(self, dirpath):
        if not os.path.exists(os.path.join(dirpath, "90-unknown")):
            return "90-unknown"
        i = 2
        while True:
            if not os.path.exists(os.path.join(dirpath, "90-unknown-%d" % (i))):
                return "90-unknown-%d" % (i)
            i += 1


class FmCheckException(Exception):

    def __init__(self, message):
        super(FmCheckException, self).__init__(message)
