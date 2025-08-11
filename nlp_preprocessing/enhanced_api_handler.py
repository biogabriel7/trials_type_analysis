#!/usr/bin/env python3
"""
Enhanced API Handler with Modern Retry Logic

This module provides an improved API handler for the clinical trial feature engineering pipeline
with the following enhancements:
- Modern retry logic using backoff decorators
- Direct JSON response format support
- Semaphore-based rate limiting
- Comprehensive API metrics tracking
- Proper error categorization and handling strategies

Requirements addressed: 3.1, 3.2, 3.3, 3.4, 3.5, 1.2
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from threading import Semaphore
from typing import Dict, List, Optional, Any, Union
import openai
import backoff
from config import PipelineConfig


class APIErrorType(Enum):
    """Categorization of API errors for proper handling strategies"""
    RATE_LIMIT = "rate_limit"
    AUTHENTICATION = "authentication"
    QUOTA_EXCEEDED = "quota_exceeded"
    NETWORK = "network"
    TIMEOUT = "timeout"
    INVALID_REQUEST = "invalid_request"
    SERVER_ERROR = "server_error"
    JSON_DECODE = "json_decode"
    UNKNOWN = "unknown"


@dataclass
class APICallMetric:
    """Individual API call metric record"""
    timestamp: datetime
    trial_id: Optional[str]
    duration_seconds: float
    success: bool
    error_type: Optional[APIErrorType] = None
    error_message: Optional[str] = None
    retry_attempt: int = 0
    tokens_used: Optional[int] = None
    model_used: str = ""


@dataclass
class APIMetrics:
    """Comprehensive API metrics tracking"""
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    total_duration_seconds: float = 0.0
    total_tokens_used: int = 0
    
    # Error tracking by type
    error_counts: Dict[APIErrorType, int] = field(default_factory=dict)
    
    # Rate limiting metrics
    rate_limit_hits: int = 0
    total_wait_time_seconds: float = 0.0
    
    # Detailed call history
    call_history: List[APICallMetric] = field(default_factory=list)
    
    def add_call(self, metric: APICallMetric) -> None:
        """Add a new API call metric"""
        self.total_calls += 1
        self.total_duration_seconds += metric.duration_seconds
        
        if metric.success:
            self.successful_calls += 1
        else:
            self.failed_calls += 1
            if metric.error_type:
                self.error_counts[metric.error_type] = self.error_counts.get(metric.error_type, 0) + 1
        
        if metric.tokens_used:
            self.total_tokens_used += metric.tokens_used
            
        if metric.error_type == APIErrorType.RATE_LIMIT:
            self.rate_limit_hits += 1
            
        self.call_history.append(metric)
    
    def get_success_rate(self) -> float:
        """Calculate success rate percentage"""
        if self.total_calls == 0:
            return 0.0
        return (self.successful_calls / self.total_calls) * 100
    
    def get_average_duration(self) -> float:
        """Calculate average call duration in seconds"""
        if self.total_calls == 0:
            return 0.0
        return self.total_duration_seconds / self.total_calls
    
    def get_calls_per_minute(self) -> float:
        """Calculate current calls per minute rate"""
        if not self.call_history:
            return 0.0
        
        # Look at calls in the last minute
        one_minute_ago = datetime.now() - timedelta(minutes=1)
        recent_calls = [call for call in self.call_history if call.timestamp >= one_minute_ago]
        return len(recent_calls)
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of errors by type"""
        return {
            "total_errors": self.failed_calls,
            "error_rate_percent": (self.failed_calls / max(self.total_calls, 1)) * 100,
            "errors_by_type": {error_type.value: count for error_type, count in self.error_counts.items()},
            "rate_limit_hits": self.rate_limit_hits
        }


class RateLimiter:
    """Semaphore-based rate limiting with configurable RPM/TPM limits"""
    
    def __init__(self, requests_per_minute: int = 500, tokens_per_minute: int = 10000):
        self.requests_per_minute = requests_per_minute
        self.tokens_per_minute = tokens_per_minute
        
        # Semaphore for request rate limiting
        self.request_semaphore = Semaphore(requests_per_minute)
        
        # Track request timestamps for sliding window
        self.request_timestamps: List[datetime] = []
        self.token_usage_history: List[tuple[datetime, int]] = []
        
        self._lock = asyncio.Lock() if asyncio.iscoroutinefunction(self.__init__) else None
    
    async def acquire(self, estimated_tokens: int = 100) -> None:
        """Acquire rate limit permission before making API call"""
        current_time = datetime.now()
        
        # Clean old timestamps (older than 1 minute)
        cutoff_time = current_time - timedelta(minutes=1)
        self.request_timestamps = [ts for ts in self.request_timestamps if ts >= cutoff_time]
        self.token_usage_history = [(ts, tokens) for ts, tokens in self.token_usage_history if ts >= cutoff_time]
        
        # Check if we're within rate limits
        if len(self.request_timestamps) >= self.requests_per_minute:
            # Wait until we can make another request
            oldest_request = min(self.request_timestamps)
            wait_time = 60 - (current_time - oldest_request).total_seconds()
            if wait_time > 0:
                await asyncio.sleep(wait_time)
        
        # Check token rate limit
        current_token_usage = sum(tokens for _, tokens in self.token_usage_history)
        if current_token_usage + estimated_tokens > self.tokens_per_minute:
            # Wait for token limit to reset
            if self.token_usage_history:
                oldest_token_usage = min(self.token_usage_history, key=lambda x: x[0])
                wait_time = 60 - (current_time - oldest_token_usage[0]).total_seconds()
                if wait_time > 0:
                    await asyncio.sleep(wait_time)
        
        # Record this request
        self.request_timestamps.append(current_time)
        self.token_usage_history.append((current_time, estimated_tokens))
    
    def acquire_sync(self, estimated_tokens: int = 100) -> None:
        """Synchronous version of acquire for non-async contexts"""
        current_time = datetime.now()
        
        # Clean old timestamps
        cutoff_time = current_time - timedelta(minutes=1)
        self.request_timestamps = [ts for ts in self.request_timestamps if ts >= cutoff_time]
        self.token_usage_history = [(ts, tokens) for ts, tokens in self.token_usage_history if ts >= cutoff_time]
        
        # Check request rate limit
        if len(self.request_timestamps) >= self.requests_per_minute:
            oldest_request = min(self.request_timestamps)
            wait_time = 60 - (current_time - oldest_request).total_seconds()
            if wait_time > 0:
                time.sleep(wait_time)
        
        # Check token rate limit
        current_token_usage = sum(tokens for _, tokens in self.token_usage_history)
        if current_token_usage + estimated_tokens > self.tokens_per_minute:
            if self.token_usage_history:
                oldest_token_usage = min(self.token_usage_history, key=lambda x: x[0])
                wait_time = 60 - (current_time - oldest_token_usage[0]).total_seconds()
                if wait_time > 0:
                    time.sleep(wait_time)
        
        # Record this request
        self.request_timestamps.append(current_time)
        self.token_usage_history.append((current_time, estimated_tokens))


class EnhancedAPIHandler:
    """
    Enhanced API handler with modern retry logic, rate limiting, and comprehensive metrics
    
    Features:
    - Backoff decorators for intelligent retry logic
    - Direct JSON response format support
    - Semaphore-based rate limiting
    - Comprehensive metrics tracking
    - Proper error categorization and handling
    """
    
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.client = openai.OpenAI(
            api_key=config.api.api_key,
            base_url=config.api.base_url,
            timeout=config.api.timeout_seconds
        )
        
        # Initialize rate limiter
        self.rate_limiter = RateLimiter(
            requests_per_minute=config.concurrency.rate_limit_rpm,
            tokens_per_minute=config.concurrency.rate_limit_tpm
        ) if config.concurrency.enable_rate_limiting else None
        
        # Initialize metrics tracking
        self.metrics = APIMetrics()
        
        # Set up logging
        self.logger = logging.getLogger(__name__)
        
        # Error handling configuration
        self.max_retries = config.api.max_retries
        self.backoff_factor = config.concurrency.backoff_factor
        self.max_backoff_seconds = config.concurrency.max_backoff_seconds
    
    def _categorize_error(self, error: Exception) -> APIErrorType:
        """Categorize API errors for proper handling strategies"""
        if isinstance(error, openai.RateLimitError):
            return APIErrorType.RATE_LIMIT
        elif isinstance(error, openai.AuthenticationError):
            return APIErrorType.AUTHENTICATION
        elif isinstance(error, openai.PermissionDeniedError):
            return APIErrorType.QUOTA_EXCEEDED
        elif isinstance(error, openai.APIConnectionError):
            return APIErrorType.NETWORK
        elif isinstance(error, openai.APITimeoutError):
            return APIErrorType.TIMEOUT
        elif isinstance(error, openai.BadRequestError):
            return APIErrorType.INVALID_REQUEST
        elif isinstance(error, openai.InternalServerError):
            return APIErrorType.SERVER_ERROR
        elif isinstance(error, json.JSONDecodeError):
            return APIErrorType.JSON_DECODE
        else:
            return APIErrorType.UNKNOWN
    
    def _should_retry(self, error: Exception) -> bool:
        """Determine if an error should trigger a retry"""
        error_type = self._categorize_error(error)
        
        # Don't retry authentication or quota errors
        if error_type in [APIErrorType.AUTHENTICATION, APIErrorType.QUOTA_EXCEEDED, APIErrorType.INVALID_REQUEST]:
            return False
        
        # Retry rate limits, network issues, timeouts, and server errors
        return error_type in [
            APIErrorType.RATE_LIMIT,
            APIErrorType.NETWORK,
            APIErrorType.TIMEOUT,
            APIErrorType.SERVER_ERROR,
            APIErrorType.JSON_DECODE,
            APIErrorType.UNKNOWN
        ]
    
    def _get_retry_after_delay(self, error: Exception) -> Optional[float]:
        """Extract Retry-After delay from rate limit errors"""
        if isinstance(error, openai.RateLimitError):
            # Try to extract Retry-After header value
            if hasattr(error, 'response') and error.response:
                retry_after = error.response.headers.get('Retry-After')
                if retry_after:
                    try:
                        return float(retry_after)
                    except ValueError:
                        pass
        return None
    
    @backoff.on_exception(
        backoff.expo,
        (openai.RateLimitError, openai.APIConnectionError, openai.APITimeoutError, 
         openai.InternalServerError, json.JSONDecodeError),
        max_tries=3,
        max_time=300,  # Maximum 5 minutes of retrying
        jitter=backoff.full_jitter,
        giveup=lambda e: not EnhancedAPIHandler._static_should_retry(e)
    )
    def call_api_with_retry(self, prompt: str, trial_id: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        """
        Make API call with intelligent retry logic and comprehensive error handling
        
        Args:
            prompt: The prompt to send to the API
            trial_id: Optional trial ID for tracking purposes
            **kwargs: Additional parameters for the API call
            
        Returns:
            Dict containing the API response
            
        Raises:
            Various OpenAI exceptions for non-retryable errors
        """
        start_time = datetime.now()
        
        try:
            # Apply rate limiting if enabled
            if self.rate_limiter:
                estimated_tokens = len(prompt.split()) * 1.3  # Rough token estimation
                self.rate_limiter.acquire_sync(int(estimated_tokens))
            
            # Make the API call with JSON response format
            response = self.client.chat.completions.create(
                model=self.config.api.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=self.config.api.temperature,
                max_tokens=kwargs.get('max_tokens', 1000),
                response_format={"type": "json_object"},  # Direct JSON response
                **{k: v for k, v in kwargs.items() if k != 'max_tokens'}
            )
            
            # Extract and parse response
            content = response.choices[0].message.content
            
            # Parse JSON response
            try:
                result = json.loads(content)
            except json.JSONDecodeError as e:
                self.logger.warning(f"Failed to parse JSON response for trial {trial_id}: {e}")
                # Try to clean and re-parse
                cleaned_content = content.strip()
                if cleaned_content.startswith('```json'):
                    cleaned_content = cleaned_content.replace('```json\n', '').replace('\n```', '').strip()
                result = json.loads(cleaned_content)
            
            # Record successful call metrics
            duration = (datetime.now() - start_time).total_seconds()
            tokens_used = response.usage.total_tokens if response.usage else None
            
            metric = APICallMetric(
                timestamp=start_time,
                trial_id=trial_id,
                duration_seconds=duration,
                success=True,
                tokens_used=tokens_used,
                model_used=self.config.api.model
            )
            self.metrics.add_call(metric)
            
            self.logger.debug(f"Successful API call for trial {trial_id} in {duration:.2f}s")
            
            return result
            
        except Exception as e:
            # Record failed call metrics
            duration = (datetime.now() - start_time).total_seconds()
            error_type = self._categorize_error(e)
            
            metric = APICallMetric(
                timestamp=start_time,
                trial_id=trial_id,
                duration_seconds=duration,
                success=False,
                error_type=error_type,
                error_message=str(e),
                model_used=self.config.api.model
            )
            self.metrics.add_call(metric)
            
            # Handle Retry-After for rate limits
            if error_type == APIErrorType.RATE_LIMIT:
                retry_delay = self._get_retry_after_delay(e)
                if retry_delay:
                    self.logger.info(f"Rate limited, waiting {retry_delay}s as requested by API")
                    time.sleep(retry_delay)
            
            self.logger.error(f"API call failed for trial {trial_id}: {error_type.value} - {str(e)}")
            
            # Re-raise for backoff decorator to handle
            raise
    
    @staticmethod
    def _static_should_retry(error: Exception) -> bool:
        """Static version of should_retry for use in backoff decorator"""
        if isinstance(error, (openai.AuthenticationError, openai.PermissionDeniedError)):
            return False
        if isinstance(error, openai.BadRequestError):
            return False
        return True
    
    def get_default_response(self, error_context: str = "") -> Dict[str, Any]:
        """
        Generate a default response for failed API calls
        
        Args:
            error_context: Context about the error for logging
            
        Returns:
            Default response dictionary
        """
        return {
            "error": "api_call_failed",
            "error_context": error_context,
            "timestamp": datetime.now().isoformat(),
            "default_response": True
        }
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get comprehensive metrics summary"""
        return {
            "total_calls": self.metrics.total_calls,
            "success_rate_percent": self.metrics.get_success_rate(),
            "average_duration_seconds": self.metrics.get_average_duration(),
            "current_calls_per_minute": self.metrics.get_calls_per_minute(),
            "total_tokens_used": self.metrics.total_tokens_used,
            "error_summary": self.metrics.get_error_summary(),
            "rate_limiting": {
                "enabled": self.rate_limiter is not None,
                "requests_per_minute_limit": self.rate_limiter.requests_per_minute if self.rate_limiter else None,
                "tokens_per_minute_limit": self.rate_limiter.tokens_per_minute if self.rate_limiter else None
            }
        }
    
    def reset_metrics(self) -> None:
        """Reset all metrics (useful for testing or long-running processes)"""
        self.metrics = APIMetrics()
        self.logger.info("API metrics reset")
    
    def export_metrics(self, filepath: str) -> None:
        """Export detailed metrics to JSON file"""
        metrics_data = {
            "summary": self.get_metrics_summary(),
            "detailed_history": [
                {
                    "timestamp": call.timestamp.isoformat(),
                    "trial_id": call.trial_id,
                    "duration_seconds": call.duration_seconds,
                    "success": call.success,
                    "error_type": call.error_type.value if call.error_type else None,
                    "error_message": call.error_message,
                    "retry_attempt": call.retry_attempt,
                    "tokens_used": call.tokens_used,
                    "model_used": call.model_used
                }
                for call in self.metrics.call_history
            ]
        }
        
        with open(filepath, 'w') as f:
            json.dump(metrics_data, f, indent=2)
        
        self.logger.info(f"Metrics exported to {filepath}")


# Convenience function for backward compatibility
def create_api_handler(config: PipelineConfig) -> EnhancedAPIHandler:
    """Create and return an EnhancedAPIHandler instance"""
    return EnhancedAPIHandler(config)


if __name__ == "__main__":
    # Example usage and testing
    from config import ConfigLoader
    
    try:
        # Load configuration
        config = ConfigLoader.load_from_env()
        
        # Create API handler
        api_handler = EnhancedAPIHandler(config)
        
        # Test API call
        test_prompt = """
        Analyze this sample clinical trial data and return a JSON response:
        
        Title: "Phase 2 Study of Drug X in ALS Patients"
        
        Return JSON with these fields:
        {
          "phase": "2",
          "study_type": "interventional",
          "disease": "ALS"
        }
        """
        
        print("Testing API handler...")
        result = api_handler.call_api_with_retry(test_prompt, trial_id="test_001")
        print(f"API Response: {result}")
        
        # Print metrics
        print("\nAPI Metrics:")
        metrics = api_handler.get_metrics_summary()
        for key, value in metrics.items():
            print(f"  {key}: {value}")
            
    except Exception as e:
        print(f"Error testing API handler: {e}")