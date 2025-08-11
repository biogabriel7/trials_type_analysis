#!/usr/bin/env python3
"""
Configuration Management System for Clinical Trial Feature Engineering Pipeline

This module provides a modern, type-safe configuration system with support for:
- Dataclass-based configuration with type hints
- YAML and JSON configuration file loading
- Environment variable loading with python-dotenv
- Configuration validation with clear error messages
- Multiple environment support (dev, staging, prod)
"""

import os
import json
import yaml
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Union, Any
from datetime import datetime
import logging

try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False
    logging.warning("python-dotenv not available. Environment variable loading from .env files disabled.")


@dataclass
class APIConfig:
    """API-related configuration settings"""
    api_key: str
    model: str = 'gpt-4o-mini'
    temperature: float = 0.1
    max_retries: int = 3
    timeout_seconds: int = 30
    base_url: Optional[str] = None


@dataclass
class ConcurrencyConfig:
    """Concurrency and rate limiting configuration"""
    max_workers: int = 5
    batch_size: int = 10
    rate_limit_rpm: int = 500
    rate_limit_tpm: int = 10000
    enable_rate_limiting: bool = True
    backoff_factor: float = 2.0
    max_backoff_seconds: int = 60


@dataclass
class PersistenceConfig:
    """Data persistence and output configuration"""
    output_format: str = 'csv'  # csv, parquet, sqlite, json
    incremental_save: bool = True
    checkpoint_frequency: int = 50
    backup_enabled: bool = True
    compression: Optional[str] = None  # gzip, bz2, xz
    
    def __post_init__(self):
        """Validate output format"""
        valid_formats = {'csv', 'parquet', 'sqlite', 'json'}
        if self.output_format not in valid_formats:
            raise ValueError(f"output_format must be one of {valid_formats}, got '{self.output_format}'")


@dataclass
class PathConfig:
    """File and directory path configuration"""
    input_file: Path
    output_dir: Path
    config_file: Optional[Path] = None
    log_dir: Optional[Path] = None
    checkpoint_dir: Optional[Path] = None
    
    def __post_init__(self):
        """Convert string paths to Path objects and validate"""
        # Convert strings to Path objects
        if isinstance(self.input_file, str):
            self.input_file = Path(self.input_file)
        if isinstance(self.output_dir, str):
            self.output_dir = Path(self.output_dir)
        if self.config_file and isinstance(self.config_file, str):
            self.config_file = Path(self.config_file)
        if self.log_dir and isinstance(self.log_dir, str):
            self.log_dir = Path(self.log_dir)
        if self.checkpoint_dir and isinstance(self.checkpoint_dir, str):
            self.checkpoint_dir = Path(self.checkpoint_dir)
        
        # Set defaults for optional paths
        if self.log_dir is None:
            self.log_dir = self.output_dir / 'logs'
        if self.checkpoint_dir is None:
            self.checkpoint_dir = self.output_dir / 'checkpoints'


@dataclass
class LoggingConfig:
    """Logging and observability configuration"""
    level: str = 'INFO'
    format: str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    enable_structured_logging: bool = True
    log_to_file: bool = True
    log_to_console: bool = True
    max_log_file_size_mb: int = 100
    log_retention_days: int = 30
    
    def __post_init__(self):
        """Validate logging level"""
        valid_levels = {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'}
        if self.level.upper() not in valid_levels:
            raise ValueError(f"log_level must be one of {valid_levels}, got '{self.level}'")
        self.level = self.level.upper()


@dataclass
class FeatureConfig:
    """Feature extraction specific configuration"""
    enable_computed_features: bool = True
    enable_text_features: bool = True
    complexity_scoring_enabled: bool = True
    enrollment_difficulty_scoring_enabled: bool = True
    feature_validation_enabled: bool = True


@dataclass
class PipelineConfig:
    """Main configuration class containing all sub-configurations"""
    api: APIConfig
    concurrency: ConcurrencyConfig
    persistence: PersistenceConfig
    paths: PathConfig
    logging: LoggingConfig
    features: FeatureConfig = field(default_factory=FeatureConfig)
    
    # Metadata
    environment: str = 'development'
    version: str = '1.0.0'
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Post-initialization validation"""
        # Ensure output directory exists
        self.paths.output_dir.mkdir(parents=True, exist_ok=True)
        self.paths.log_dir.mkdir(parents=True, exist_ok=True)
        self.paths.checkpoint_dir.mkdir(parents=True, exist_ok=True)


class ConfigValidationError(Exception):
    """Custom exception for configuration validation errors"""
    pass


class ConfigLoader:
    """Configuration loader with support for multiple sources and formats"""
    
    @staticmethod
    def load_from_file(config_path: Union[str, Path]) -> PipelineConfig:
        """
        Load configuration from YAML or JSON file
        
        Args:
            config_path: Path to configuration file (.yaml, .yml, or .json)
            
        Returns:
            PipelineConfig instance
            
        Raises:
            ConfigValidationError: If configuration is invalid
            FileNotFoundError: If configuration file doesn't exist
        """
        config_path = Path(config_path)
        
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                if config_path.suffix.lower() in ['.yaml', '.yml']:
                    config_data = yaml.safe_load(f)
                elif config_path.suffix.lower() == '.json':
                    config_data = json.load(f)
                else:
                    raise ConfigValidationError(f"Unsupported configuration file format: {config_path.suffix}")
            
            return ConfigLoader._build_config_from_dict(config_data)
            
        except yaml.YAMLError as e:
            raise ConfigValidationError(f"Invalid YAML in configuration file: {e}")
        except json.JSONDecodeError as e:
            raise ConfigValidationError(f"Invalid JSON in configuration file: {e}")
        except Exception as e:
            raise ConfigValidationError(f"Error loading configuration file: {e}")
    
    @staticmethod
    def load_from_env(env_file: Optional[Union[str, Path]] = None) -> PipelineConfig:
        """
        Load configuration from environment variables
        
        Args:
            env_file: Optional path to .env file to load first
            
        Returns:
            PipelineConfig instance
            
        Raises:
            ConfigValidationError: If required environment variables are missing
        """
        # Load .env file if specified and dotenv is available
        if env_file and DOTENV_AVAILABLE:
            load_dotenv(env_file)
        elif DOTENV_AVAILABLE:
            # Try to load .env from current directory
            load_dotenv()
        
        # Build configuration from environment variables
        try:
            api_config = APIConfig(
                api_key=ConfigLoader._get_env_var('OPENAI_API_KEY', required=True),
                model=ConfigLoader._get_env_var('OPENAI_MODEL', 'gpt-4o-mini'),
                temperature=float(ConfigLoader._get_env_var('OPENAI_TEMPERATURE', '0.1')),
                max_retries=int(ConfigLoader._get_env_var('API_MAX_RETRIES', '3')),
                timeout_seconds=int(ConfigLoader._get_env_var('API_TIMEOUT_SECONDS', '30')),
                base_url=ConfigLoader._get_env_var('OPENAI_BASE_URL', None)
            )
            
            concurrency_config = ConcurrencyConfig(
                max_workers=int(ConfigLoader._get_env_var('MAX_WORKERS', '5')),
                batch_size=int(ConfigLoader._get_env_var('BATCH_SIZE', '10')),
                rate_limit_rpm=int(ConfigLoader._get_env_var('RATE_LIMIT_RPM', '500')),
                rate_limit_tpm=int(ConfigLoader._get_env_var('RATE_LIMIT_TPM', '10000')),
                enable_rate_limiting=ConfigLoader._get_env_var('ENABLE_RATE_LIMITING', 'true').lower() == 'true',
                backoff_factor=float(ConfigLoader._get_env_var('BACKOFF_FACTOR', '2.0')),
                max_backoff_seconds=int(ConfigLoader._get_env_var('MAX_BACKOFF_SECONDS', '60'))
            )
            
            persistence_config = PersistenceConfig(
                output_format=ConfigLoader._get_env_var('OUTPUT_FORMAT', 'csv'),
                incremental_save=ConfigLoader._get_env_var('INCREMENTAL_SAVE', 'true').lower() == 'true',
                checkpoint_frequency=int(ConfigLoader._get_env_var('CHECKPOINT_FREQUENCY', '50')),
                backup_enabled=ConfigLoader._get_env_var('BACKUP_ENABLED', 'true').lower() == 'true',
                compression=ConfigLoader._get_env_var('COMPRESSION', None)
            )
            
            path_config = PathConfig(
                input_file=Path(ConfigLoader._get_env_var('INPUT_FILE', 'api_calls/trials_output.json')),
                output_dir=Path(ConfigLoader._get_env_var('OUTPUT_DIR', 'output')),
                config_file=Path(ConfigLoader._get_env_var('CONFIG_FILE')) if ConfigLoader._get_env_var('CONFIG_FILE') else None,
                log_dir=Path(ConfigLoader._get_env_var('LOG_DIR')) if ConfigLoader._get_env_var('LOG_DIR') else None,
                checkpoint_dir=Path(ConfigLoader._get_env_var('CHECKPOINT_DIR')) if ConfigLoader._get_env_var('CHECKPOINT_DIR') else None
            )
            
            logging_config = LoggingConfig(
                level=ConfigLoader._get_env_var('LOG_LEVEL', 'INFO'),
                format=ConfigLoader._get_env_var('LOG_FORMAT', '%(asctime)s - %(name)s - %(levelname)s - %(message)s'),
                enable_structured_logging=ConfigLoader._get_env_var('ENABLE_STRUCTURED_LOGGING', 'true').lower() == 'true',
                log_to_file=ConfigLoader._get_env_var('LOG_TO_FILE', 'true').lower() == 'true',
                log_to_console=ConfigLoader._get_env_var('LOG_TO_CONSOLE', 'true').lower() == 'true',
                max_log_file_size_mb=int(ConfigLoader._get_env_var('MAX_LOG_FILE_SIZE_MB', '100')),
                log_retention_days=int(ConfigLoader._get_env_var('LOG_RETENTION_DAYS', '30'))
            )
            
            features_config = FeatureConfig(
                enable_computed_features=ConfigLoader._get_env_var('ENABLE_COMPUTED_FEATURES', 'true').lower() == 'true',
                enable_text_features=ConfigLoader._get_env_var('ENABLE_TEXT_FEATURES', 'true').lower() == 'true',
                complexity_scoring_enabled=ConfigLoader._get_env_var('COMPLEXITY_SCORING_ENABLED', 'true').lower() == 'true',
                enrollment_difficulty_scoring_enabled=ConfigLoader._get_env_var('ENROLLMENT_DIFFICULTY_SCORING_ENABLED', 'true').lower() == 'true',
                feature_validation_enabled=ConfigLoader._get_env_var('FEATURE_VALIDATION_ENABLED', 'true').lower() == 'true'
            )
            
            return PipelineConfig(
                api=api_config,
                concurrency=concurrency_config,
                persistence=persistence_config,
                paths=path_config,
                logging=logging_config,
                features=features_config,
                environment=ConfigLoader._get_env_var('ENVIRONMENT', 'development'),
                version=ConfigLoader._get_env_var('VERSION', '1.0.0')
            )
            
        except ConfigValidationError:
            # Re-raise ConfigValidationError as-is
            raise
        except ValueError as e:
            raise ConfigValidationError(f"Invalid environment variable value: {e}")
        except Exception as e:
            raise ConfigValidationError(f"Error loading configuration from environment: {e}")
    
    @staticmethod
    def load_with_overrides(config_path: Union[str, Path], env_overrides: bool = True) -> PipelineConfig:
        """
        Load configuration from file with optional environment variable overrides
        
        Args:
            config_path: Path to configuration file
            env_overrides: Whether to allow environment variables to override file settings
            
        Returns:
            PipelineConfig instance
        """
        # Load base configuration from file
        config = ConfigLoader.load_from_file(config_path)
        
        if env_overrides:
            # Override with environment variables if they exist
            if DOTENV_AVAILABLE:
                load_dotenv()
            
            # Override API settings
            if os.getenv('OPENAI_API_KEY'):
                config.api.api_key = os.getenv('OPENAI_API_KEY')
            if os.getenv('OPENAI_MODEL'):
                config.api.model = os.getenv('OPENAI_MODEL')
            if os.getenv('OPENAI_TEMPERATURE'):
                config.api.temperature = float(os.getenv('OPENAI_TEMPERATURE'))
            
            # Override concurrency settings
            if os.getenv('MAX_WORKERS'):
                config.concurrency.max_workers = int(os.getenv('MAX_WORKERS'))
            if os.getenv('BATCH_SIZE'):
                config.concurrency.batch_size = int(os.getenv('BATCH_SIZE'))
            
            # Override logging settings
            if os.getenv('LOG_LEVEL'):
                config.logging.level = os.getenv('LOG_LEVEL').upper()
            
            # Override environment
            if os.getenv('ENVIRONMENT'):
                config.environment = os.getenv('ENVIRONMENT')
        
        return config
    
    @staticmethod
    def validate_config(config: PipelineConfig) -> List[str]:
        """
        Validate configuration and return list of validation errors
        
        Args:
            config: Configuration to validate
            
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        # Validate API configuration
        if not config.api.api_key:
            errors.append("API key is required")
        if config.api.temperature < 0 or config.api.temperature > 2:
            errors.append("API temperature must be between 0 and 2")
        if config.api.max_retries < 0:
            errors.append("API max_retries must be non-negative")
        
        # Validate concurrency configuration
        if config.concurrency.max_workers < 1:
            errors.append("max_workers must be at least 1")
        if config.concurrency.batch_size < 1:
            errors.append("batch_size must be at least 1")
        if config.concurrency.rate_limit_rpm < 1:
            errors.append("rate_limit_rpm must be at least 1")
        
        # Validate persistence configuration
        if config.persistence.checkpoint_frequency < 1:
            errors.append("checkpoint_frequency must be at least 1")
        
        # Validate paths
        if not config.paths.input_file.exists():
            errors.append(f"Input file does not exist: {config.paths.input_file}")
        
        # Validate logging configuration
        valid_levels = {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'}
        if config.logging.level not in valid_levels:
            errors.append(f"Invalid log level: {config.logging.level}")
        
        return errors
    
    @staticmethod
    def _get_env_var(name: str, default: Optional[str] = None, required: bool = False) -> str:
        """Get environment variable with optional default and required check"""
        value = os.getenv(name, default)
        if required and not value:
            raise ConfigValidationError(f"Required environment variable not set: {name}")
        return value
    
    @staticmethod
    def _build_config_from_dict(config_data: Dict[str, Any]) -> PipelineConfig:
        """Build PipelineConfig from dictionary data"""
        try:
            # Extract nested configurations
            api_data = config_data.get('api', {})
            concurrency_data = config_data.get('concurrency', {})
            persistence_data = config_data.get('persistence', {})
            paths_data = config_data.get('paths', {})
            logging_data = config_data.get('logging', {})
            features_data = config_data.get('features', {})
            
            # Build sub-configurations
            api_config = APIConfig(**api_data)
            concurrency_config = ConcurrencyConfig(**concurrency_data)
            persistence_config = PersistenceConfig(**persistence_data)
            path_config = PathConfig(**paths_data)
            logging_config = LoggingConfig(**logging_data)
            features_config = FeatureConfig(**features_data)
            
            # Build main configuration
            main_config_data = {
                'api': api_config,
                'concurrency': concurrency_config,
                'persistence': persistence_config,
                'paths': path_config,
                'logging': logging_config,
                'features': features_config,
                'environment': config_data.get('environment', 'development'),
                'version': config_data.get('version', '1.0.0')
            }
            
            return PipelineConfig(**main_config_data)
            
        except TypeError as e:
            raise ConfigValidationError(f"Invalid configuration structure: {e}")
        except Exception as e:
            raise ConfigValidationError(f"Error building configuration: {e}")


def create_example_config(output_path: Union[str, Path], format: str = 'yaml') -> None:
    """
    Create an example configuration file
    
    Args:
        output_path: Path where to save the example configuration
        format: Configuration format ('yaml' or 'json')
    """
    example_config = {
        'api': {
            'api_key': '${OPENAI_API_KEY}',  # Will be loaded from environment
            'model': 'gpt-4o-mini',
            'temperature': 0.1,
            'max_retries': 3,
            'timeout_seconds': 30
        },
        'concurrency': {
            'max_workers': 5,
            'batch_size': 10,
            'rate_limit_rpm': 500,
            'rate_limit_tpm': 10000,
            'enable_rate_limiting': True,
            'backoff_factor': 2.0,
            'max_backoff_seconds': 60
        },
        'persistence': {
            'output_format': 'csv',
            'incremental_save': True,
            'checkpoint_frequency': 50,
            'backup_enabled': True,
            'compression': None
        },
        'paths': {
            'input_file': 'api_calls/trials_output.json',
            'output_dir': 'output',
            'log_dir': None,  # Will default to output_dir/logs
            'checkpoint_dir': None  # Will default to output_dir/checkpoints
        },
        'logging': {
            'level': 'INFO',
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            'enable_structured_logging': True,
            'log_to_file': True,
            'log_to_console': True,
            'max_log_file_size_mb': 100,
            'log_retention_days': 30
        },
        'features': {
            'enable_computed_features': True,
            'enable_text_features': True,
            'complexity_scoring_enabled': True,
            'enrollment_difficulty_scoring_enabled': True,
            'feature_validation_enabled': True
        },
        'environment': 'development',
        'version': '1.0.0'
    }
    
    output_path = Path(output_path)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        if format.lower() == 'yaml':
            yaml.dump(example_config, f, default_flow_style=False, indent=2)
        elif format.lower() == 'json':
            json.dump(example_config, f, indent=2)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    print(f"Example configuration saved to: {output_path}")


if __name__ == "__main__":
    # Example usage and testing
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'create-example':
        # Create example configuration files
        create_example_config('config/development.yaml', 'yaml')
        create_example_config('config/production.yaml', 'yaml')
        create_example_config('config/example.json', 'json')
        
        # Create example .env file
        env_content = """# Clinical Trial Pipeline Configuration
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4o-mini
OPENAI_TEMPERATURE=0.1

# Concurrency Settings
MAX_WORKERS=5
BATCH_SIZE=10
RATE_LIMIT_RPM=500

# Paths
INPUT_FILE=api_calls/trials_output.json
OUTPUT_DIR=output

# Logging
LOG_LEVEL=INFO
ENABLE_STRUCTURED_LOGGING=true

# Environment
ENVIRONMENT=development
"""
        
        with open('.env.example', 'w') as f:
            f.write(env_content)
        
        print("Example configuration files created:")
        print("- config/development.yaml")
        print("- config/production.yaml") 
        print("- config/example.json")
        print("- .env.example")
    
    else:
        # Test configuration loading
        try:
            # Test environment-based loading
            config = ConfigLoader.load_from_env()
            errors = ConfigLoader.validate_config(config)
            
            if errors:
                print("Configuration validation errors:")
                for error in errors:
                    print(f"  - {error}")
            else:
                print("Configuration loaded successfully from environment")
                print(f"Environment: {config.environment}")
                print(f"API Model: {config.api.model}")
                print(f"Max Workers: {config.concurrency.max_workers}")
                print(f"Output Format: {config.persistence.output_format}")
                
        except ConfigValidationError as e:
            print(f"Configuration error: {e}")
        except Exception as e:
            print(f"Unexpected error: {e}")