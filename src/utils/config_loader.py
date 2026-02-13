"""Configuration loader."""

import yaml
import os
from typing import Dict


def load_config(config_path: str = 'config.yaml') -> Dict:
    """
    Load configuration from YAML file.

    Args:
        config_path: Path to config file

    Returns:
        Configuration dictionary

    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If config file is invalid
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            f"Config file not found: {config_path}\n"
            f"Please copy config.example.yaml to config.yaml and fill in your details."
        )

    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Validate required fields
    required_fields = [
        ('alpaca', 'api_key'),
        ('alpaca', 'api_secret'),
        ('alpaca', 'base_url'),
        ('trading', 'mode'),
        ('trading', 'symbols'),
    ]

    for field_path in required_fields:
        current = config
        for key in field_path:
            if key not in current:
                raise ValueError(f"Missing required config field: {'.'.join(field_path)}")
            current = current[key]

    # Warnings
    if config['trading']['mode'] == 'live':
        print("\n" + "=" * 60)
        print("⚠️  WARNING: LIVE TRADING MODE ENABLED!")
        print("⚠️  This will use REAL MONEY!")
        print("⚠️  Are you sure you want to continue?")
        print("=" * 60 + "\n")

        response = input("Type 'YES' to continue with live trading: ")
        if response != 'YES':
            raise ValueError("Live trading not confirmed. Exiting.")

    return config


def validate_alpaca_keys(config: Dict) -> bool:
    """
    Validate that Alpaca keys are configured.

    Args:
        config: Configuration dictionary

    Returns:
        True if keys are valid
    """
    api_key = config['alpaca']['api_key']
    api_secret = config['alpaca']['api_secret']

    if api_key == 'YOUR_API_KEY_HERE' or api_secret == 'YOUR_SECRET_KEY_HERE':
        return False

    if not api_key or not api_secret:
        return False

    return True
