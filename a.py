import portage

class A:

    @staticmethod
    def portageGetEnabledUseFlagsByPkgName(pkgAtom):
        p = portage.db[portage.root]["porttree"].dbapi
        pkg = p.xmatch("bestmatch-visible", pkgAtom)
        return p.aux_get(pkg, ["USE"])


print(A.portageGetEnabledUseFlagsByPkgName("gnome-base/gnome-shell"))
print(A.portageGetEnabledUseFlagsByPkgName("gui-wm/wayfire"))
