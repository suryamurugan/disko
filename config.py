"""
Configuration management.

Handles loading and saving configuration with JSON persistence.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict


class Config:
    """
    Configuration manager with JSON persistence.

    Similar to Settings in Windows version but using JSON.
    """

    DEFAULT_CONFIG = {
        # Audio settings
        'device_name': 'BlackHole 2ch',
        'sample_rate': 44100,
        'blocksize': 2048,
        'channels': 2,
        'silence_threshold': 0.001,

        # FFT settings
        'min_freq': 40.0,
        'max_freq': 10000.0,
        'distribution': 'logarithmic',  # or 'linear'
        'scaling': 'sqrt',  # 'linear', 'sqrt', 'log'
        'window_type': 'flattop',

        # Gain settings
        'auto_gain': True,
        'manual_gain': 50.0,

        # Network settings
        'send_mode': 'BROADCAST_LAN',  # BROADCAST_LAN, MULTICAST, TARGET_LIST
        'sr_port': 11988,
        'local_ip': None,
        'subnet_addresses': [],
        'target_ips': [],
        'multicast_group': '239.0.0.1',

        # Application settings
        'start_minimized': False,
        'log_level': 'INFO'
    }

    def __init__(self, config_path: str = None):
        """
        Initialize configuration manager.

        Args:
            config_path: Path to config file (default: ~/.wled_audio_server/config.json)
        """
        if config_path is None:
            config_dir = Path.home() / '.wled_audio_server'
            config_dir.mkdir(exist_ok=True)
            config_path = config_dir / 'config.json'

        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = self.DEFAULT_CONFIG.copy()

        # Load existing config
        self.load()

    def load(self):
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    loaded = json.load(f)
                    self.config.update(loaded)
                print(f"Configuration loaded from {self.config_path}")
            except Exception as e:
                print(f"Error loading config: {e}, using defaults")

    def save(self):
        """Save configuration to file."""
        try:
            with open(self.config_path, 'w') as f:
                json.dump(self.config, f, indent=2)
            print(f"Configuration saved to {self.config_path}")
        except Exception as e:
            print(f"Error saving config: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value.

        Args:
            key: Configuration key
            default: Default value if key not found

        Returns:
            Configuration value
        """
        return self.config.get(key, default)

    def set(self, key: str, value: Any):
        """
        Set configuration value.

        Args:
            key: Configuration key
            value: Value to set
        """
        self.config[key] = value

    def __getitem__(self, key: str) -> Any:
        """Get configuration value using [] syntax."""
        return self.config[key]

    def __setitem__(self, key: str, value: Any):
        """Set configuration value using [] syntax."""
        self.config[key] = value


if __name__ == "__main__":
    config = Config()

    # Get values
    print(f"Device: {config.get('device_name')}")
    print(f"Sample rate: {config['sample_rate']}")

    # Set values
    config.set('target_ips', ['192.168.1.50', '192.168.1.51'])
    config.save()
