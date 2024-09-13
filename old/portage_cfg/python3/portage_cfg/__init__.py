from .base import PortageConfigBase
from .world_file import WorldFile
from .use_flags import UseFlags
from .repos_conf import ReposConf
from .package_manager import PackageManager
from .make_conf import MakeConf

class PortageConfig:
    def __init__(self, portage_dir: str = "/etc/portage"):
        self.world_file = WorldFile(portage_dir)
        self.use_flags = UseFlags(portage_dir)
        self.repos_conf = ReposConf(portage_dir)
        self.package_manager = PackageManager(portage_dir)
        self.make_conf = MakeConf(portage_dir)

    def check_portage_cfg(self, full_check: bool = True) -> None:
        """
        Check the Portage configuration.
        
        :param full_check: Whether to perform a full check or not.
        """
        # Implement the check logic here
        pass

# Add more classes as needed for other Portage configuration file types