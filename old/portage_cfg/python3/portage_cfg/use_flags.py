import os
import subprocess
from typing import List
from .base import PortageConfigBase

class UseFlags(PortageConfigBase):
    def get_use_flags(self, package: str) -> List[str]:
        cmd = ["equery", "uses", package]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return [line.split()[0] for line in result.stdout.strip().split("\n") if line.startswith("+") or line.startswith("-")]

    def set_use_flags(self, package: str, flags: List[str]) -> None:
        package_use_dir = os.path.join(self.portage_dir, "package.use")
        os.makedirs(package_use_dir, exist_ok=True)
        
        package_use_file = os.path.join(package_use_dir, package.replace("/", "-"))
        with open(package_use_file, "w") as f:
            f.write(f"{package} {' '.join(flags)}\n")

    def remove_auto_use_file(self) -> None:
        auto_use_file = os.path.join(self.portage_dir, "package.use", "99-autouse")
        if os.path.exists(auto_use_file):
            os.remove(auto_use_file)