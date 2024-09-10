#!/usr/bin/python3
# -*- coding: utf-8; tab-width: 4; indent-tabs-mode: t -*-

import os
import io
import sys
import gzip
import mrget
import shutil
import subprocess
import lxml.html
import urllib.request


def findKernelVersion(url, typename):
    with urllib.request.urlopen(url, timeout=60) as resp:
        if resp.info().get('Content-Encoding') is None:
            fakef = resp
        elif resp.info().get('Content-Encoding') == 'gzip':
            fakef = io.BytesIO(resp.read())
            fakef = gzip.GzipFile(fileobj=fakef)
        else:
            assert False
        root = lxml.html.parse(fakef)

        td = root.xpath(".//td[text()='%s:']" % (typename))[0]
        td = td.getnext()
        while len(td) > 0:
            td = td[0]
        return td.text


def download(version, kernelFile):
    subdir = None
    for i in range(3, 9):
        if version.startswith(str(i)):
            subdir = "v%d.x" % (i)
    assert subdir is not None

    urlKernelFile = os.path.join(subdir, kernelFile)
    excp = None
    for url in mrget.target_urls("mirror://kernel-org-pub/linux/kernel/%s" % (urlKernelFile), protocols=["http", "https", "ftp"]):
        try:
            subprocess.check_call(["wget", "-c", url])
            excp = None
            break
        except subprocess.CalledProcessError as e:
            excp = e
    if excp is not None:
        raise excp


if __name__ == "__main__":
    ktype = "stable"
    if len(sys.argv) > 1:
        assert sys.argv[1] in ["stable", "mainline", "longterm"]
        ktype = sys.argv[1]

    url = mrget.target_urls("mirror://kernel-org")[0]
    version = findKernelVersion(url, ktype)

    kernelFile = "linux-%s.tar.xz" % (version)
    fullKernelFile = os.path.join("/var/cache/bbki/distfiles", kernelFile)
    if os.path.exists(fullKernelFile):
        shutil.copy(fullKernelFile, kernelFile)
    else:
        download(version, kernelFile)
    subprocess.run(["tar", "-xJf", kernelFile])
