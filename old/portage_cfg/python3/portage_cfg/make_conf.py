import os
from typing import Dict, Optional
from .base import PortageConfigBase

class MakeConf(PortageConfigBase):
    def __init__(self, portage_dir: str = "/etc/portage"):
        super().__init__(portage_dir)
        self.make_conf_path = os.path.join(self.portage_dir, "make.conf")

    def read_make_conf(self) -> Dict[str, str]:
        config = {}
        if os.path.exists(self.make_conf_path):
            with open(self.make_conf_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        key, value = line.split('=', 1)
                        config[key.strip()] = value.strip().strip('"')
        return config

    def write_make_conf(self, config: Dict[str, str]) -> None:
        with open(self.make_conf_path, 'w') as f:
            for key, value in config.items():
                f.write(f'{key}="{value}"\n')

    def get_make_conf_value(self, key: str) -> Optional[str]:
        config = self.read_make_conf()
        return config.get(key)

    def set_make_conf_value(self, key: str, value: str) -> None:
        config = self.read_make_conf()
        config[key] = value
        self.write_make_conf(config)

    def remove_make_conf_value(self, key: str) -> None:
        config = self.read_make_conf()
        if key in config:
            del config[key]
            self.write_make_conf(config)