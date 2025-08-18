#!/usr/bin/env python3
"""
Comprehensive Error Handling and Recovery System

This module provides centralized error handling, circuit breaker patterns, and graceful
degradation strategies for the clinical trial feature engineering pipeline.

Features:
- ErrorRecoveryManager for centralized error handling
- Circuit breaker pattern for API failures
- Graceful degradation strategies for different error types
- Intelligent retry logic with Retry-After header support
- Detailed error context and recovery suggestions

Requirements addressed: 3.1, 3.2, 3.3, 3.4, 3.5
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from threading import Lock, RLock
from typing import Dict, List, Optional, Any, Union, Callable, Tuple
import openai
from pathlib import Path

from enhanced_api_handler import APIErrorType


class RecoveryAction(Enum):
    """Types of recovery actions that can be taken"""
    RETRY = "retry"
    RETRY_WITH_BACKOFF = "retry_with_backoff"
    SKIP = "skip"
    FAIL_FAST = "fail_fast"
    USE_DEFAULT = "use_default"
    GRACEFUL_DEGRADATION = "graceful_degradation"
    CIRCUIT_BREAK = "circuit_break"


class CircuitBreakerState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, blocking requests
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class ErrorContext:
    """Comprehensive error context information"""
    error: Exception
    error_type: APIErrorType
    trial_id: Optional[str] = None
    operation: str = ""
    attempt_number: int = 1
    timestamp: datetime = field(default_factory=datetime.now)
    
    # Additional context
    prompt_length: Optional[int] = None
    model_used: Optional[str] = None
    rate_limit_remaining: Optional[int] = None
    retry_after_seconds: Optional[float] = None
    
    # Recovery context
    is_retryable: bool = True
    max_retries: int = 3
    backoff_seconds: float = 1.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert error context to dictionary for logging"""
        return {
            "error_message": str(self.error),
            "error_type": self.error_type.value,
            "trial_id": self.trial_id,
            "operation": self.operation,
            "attempt_number": self.attempt_number,
            "timestamp": self.timestamp.isoformat(),
            "prompt_length": self.prompt_length,
            "model_used": self.model_used,
            "rate_limit_remaining": self.rate_limit_remaining,
            "retry_after_seconds": self.retry_after_seconds,
            "is_retryable": self.is_retryable,
            "max_retries": self.max_retries,
            "backoff_seconds": self.backoff_seconds
        }


@dataclass
class RecoveryStrategy:
    """Recovery strategy configuration"""
    action: RecoveryAction
    max_attempts: int = 3
    backoff_multiplier: float = 2.0
    max_backoff_seconds: float = 300.0
    jitter: bool = True
    default_response: Optional[Dict[str, Any]] = None
    recovery_suggestion: str = ""
    
    def calculate_backoff(self, attempt: int, base_delay: float = 1.0) -> float:
        """Calculate backoff delay with exponential backoff and jitter"""
        delay = base_delay * (self.backoff_multiplier ** (attempt - 1))
        delay = min(delay, self.max_backoff_seconds)
        
        if self.jitter:
            # Add jitter (±25% of delay)
            import random
            jitter_amount = delay * 0.25
            delay += random.uniform(-jitter_amount, jitter_amount)
        
        return max(0, delay)


class CircuitBreaker:
    """
    Circuit breaker implementation for API failure protection
    
    The circuit breaker prevents cascading failures by temporarily blocking
    requests when the failure rate exceeds a threshold.
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        expected_exception: type = Exception,
        name: str = "default"
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name
        
        # State management
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.success_count = 0
        
        # Thread safety
        self._lock = RLock()
        
        # Logging
        self.logger = logging.getLogger(f"{__name__}.CircuitBreaker.{name}")
    
    def __call__(self, func: Callable) -> Callable:
        """Decorator to wrap functions with circuit breaker"""
        def wrapper(*args, **kwargs):
            return self.call(func, *args, **kwargs)
        return wrapper
    
    def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""
        with self._lock:
            if self.state == CircuitBreakerState.OPEN:
                if self._should_attempt_reset():
                    self.state = CircuitBreakerState.HALF_OPEN
                    self.logger.info(f"Circuit breaker {self.name} transitioning to HALF_OPEN")
                else:
                    self.logger.warning(f"Circuit breaker {self.name} is OPEN, blocking request")
                    raise CircuitBreakerOpenError(f"Circuit breaker {self.name} is open")
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.expected_exception as e:
            self._on_failure()
            raise
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset"""
        if self.last_failure_time is None:
            return True
        
        time_since_failure = datetime.now() - self.last_failure_time
        return time_since_failure.total_seconds() >= self.recovery_timeout
    
    def _on_success(self) -> None:
        """Handle successful operation"""
        with self._lock:
            if self.state == CircuitBreakerState.HALF_OPEN:
                self.success_count += 1
                if self.success_count >= 2:  # Require 2 successes to fully close
                    self.state = CircuitBreakerState.CLOSED
                    self.failure_count = 0
                    self.success_count = 0
                    self.logger.info(f"Circuit breaker {self.name} reset to CLOSED")
            elif self.state == CircuitBreakerState.CLOSED:
                # Reset failure count on success
                self.failure_count = max(0, self.failure_count - 1)
    
    def _on_failure(self) -> None:
        """Handle failed operation"""
        with self._lock:
            self.failure_count += 1
            self.last_failure_time = datetime.now()
            
            if self.state == CircuitBreakerState.HALF_OPEN:
                # Failed during half-open, go back to open
                self.state = CircuitBreakerState.OPEN
                self.success_count = 0
                self.logger.warning(f"Circuit breaker {self.name} failed during HALF_OPEN, returning to OPEN")
            elif self.failure_count >= self.failure_threshold:
                # Too many failures, open the circuit
                self.state = CircuitBreakerState.OPEN
                self.logger.error(f"Circuit breaker {self.name} opened due to {self.failure_count} failures")
    
    def get_state(self) -> Dict[str, Any]:
        """Get current circuit breaker state"""
        with self._lock:
            return {
                "name": self.name,
                "state": self.state.value,
                "failure_count": self.failure_count,
                "success_count": self.success_count,
                "last_failure_time": self.last_failure_time.isoformat() if self.last_failure_time else None,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout
            }
    
    def reset(self) -> None:
        """Manually reset circuit breaker to closed state"""
        with self._lock:
            self.state = CircuitBreakerState.CLOSED
            self.failure_count = 0
            self.success_count = 0
            self.last_failure_time = None
            self.logger.info(f"Circuit breaker {self.name} manually reset")


class CircuitBreakerOpenError(Exception):
    """Exception raised when circuit breaker is open"""
    pass


class ErrorRecoveryManager:
    """
    Centralized error handling and recovery management system
    
    This class provides comprehensive error handling strategies, circuit breaker
    patterns, and graceful degradation for the clinical trial processing pipeline.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # Circuit breakers for different services
        self.circuit_breakers: Dict[str, CircuitBreaker] = {
            "api_calls": CircuitBreaker(
                failure_threshold=self.config.get("api_circuit_breaker_threshold", 5),
                recovery_timeout=self.config.get("api_circuit_breaker_timeout", 60.0),
                expected_exception=(openai.APIError, openai.APIConnectionError),
                name="api_calls"
            ),
            "feature_extraction": CircuitBreaker(
                failure_threshold=self.config.get("extraction_circuit_breaker_threshold", 10),
                recovery_timeout=self.config.get("extraction_circuit_breaker_timeout", 30.0),
                expected_exception=Exception,
                name="feature_extraction"
            )
        }
        
        # Recovery strategies by error type
        self.recovery_strategies: Dict[APIErrorType, RecoveryStrategy] = {
            APIErrorType.RATE_LIMIT: RecoveryStrategy(
                action=RecoveryAction.RETRY_WITH_BACKOFF,
                max_attempts=5,
                backoff_multiplier=2.0,
                max_backoff_seconds=300.0,
                recovery_suggestion="Wait for rate limit to reset, consider reducing concurrency"
            ),
            APIErrorType.NETWORK: RecoveryStrategy(
                action=RecoveryAction.RETRY_WITH_BACKOFF,
                max_attempts=3,
                backoff_multiplier=1.5,
                max_backoff_seconds=60.0,
                recovery_suggestion="Check network connectivity, retry with exponential backoff"
            ),
            APIErrorType.TIMEOUT: RecoveryStrategy(
                action=RecoveryAction.RETRY_WITH_BACKOFF,
                max_attempts=3,
                backoff_multiplier=2.0,
                max_backoff_seconds=120.0,
                recovery_suggestion="Increase timeout or reduce request complexity"
            ),
            APIErrorType.SERVER_ERROR: RecoveryStrategy(
                action=RecoveryAction.RETRY_WITH_BACKOFF,
                max_attempts=3,
                backoff_multiplier=2.0,
                max_backoff_seconds=180.0,
                recovery_suggestion="Server-side issue, retry with backoff or contact support"
            ),
            APIErrorType.AUTHENTICATION: RecoveryStrategy(
                action=RecoveryAction.FAIL_FAST,
                max_attempts=1,
                recovery_suggestion="Check API key configuration and permissions"
            ),
            APIErrorType.QUOTA_EXCEEDED: RecoveryStrategy(
                action=RecoveryAction.FAIL_FAST,
                max_attempts=1,
                recovery_suggestion="API quota exceeded, upgrade plan or wait for reset"
            ),
            APIErrorType.INVALID_REQUEST: RecoveryStrategy(
                action=RecoveryAction.USE_DEFAULT,
                max_attempts=1,
                default_response=self._get_default_trial_features(),
                recovery_suggestion="Request format issue, using default response"
            ),
            APIErrorType.JSON_DECODE: RecoveryStrategy(
                action=RecoveryAction.RETRY,
                max_attempts=2,
                recovery_suggestion="JSON parsing failed, retry or use default response"
            ),
            APIErrorType.UNKNOWN: RecoveryStrategy(
                action=RecoveryAction.RETRY_WITH_BACKOFF,
                max_attempts=2,
                backoff_multiplier=1.5,
                max_backoff_seconds=30.0,
                recovery_suggestion="Unknown error, retry with caution"
            )
        }
        
        # Error statistics
        self.error_stats: Dict[str, int] = {}
        self.recovery_stats: Dict[str, int] = {}
        self._stats_lock = Lock()
    
    def handle_api_error(self, error: Exception, context: ErrorContext) -> Tuple[RecoveryAction, Dict[str, Any]]:
        """
        Handle API errors with appropriate recovery strategy
        
        Args:
            error: The exception that occurred
            context: Error context information
            
        Returns:
            Tuple of (recovery_action, recovery_data)
        """
        # Update error statistics
        self._update_error_stats(context.error_type, context.operation)
        
        # Get recovery strategy
        strategy = self.recovery_strategies.get(context.error_type, self.recovery_strategies[APIErrorType.UNKNOWN])
        
        # Check circuit breaker
        circuit_breaker = self.circuit_breakers.get("api_calls")
        if circuit_breaker and circuit_breaker.state == CircuitBreakerState.OPEN:
            self.logger.warning(f"API circuit breaker is open, using graceful degradation for {context.trial_id}")
            return RecoveryAction.GRACEFUL_DEGRADATION, self._get_graceful_degradation_response(context)
        
        # Handle Retry-After header for rate limits
        if context.error_type == APIErrorType.RATE_LIMIT and context.retry_after_seconds:
            # Create a special strategy for retry-after to avoid jitter
            strategy = RecoveryStrategy(
                action=RecoveryAction.RETRY_WITH_BACKOFF,
                max_attempts=strategy.max_attempts,
                backoff_multiplier=1.0,
                jitter=False,  # Disable jitter for exact retry-after timing
                recovery_suggestion=strategy.recovery_suggestion
            )
            context.backoff_seconds = context.retry_after_seconds
            self.logger.info(f"Using Retry-After header: {context.retry_after_seconds}s for {context.trial_id}")
        
        # Determine recovery action
        recovery_data = {
            "strategy": strategy.action.value,
            "max_attempts": strategy.max_attempts,
            "backoff_seconds": strategy.calculate_backoff(context.attempt_number, context.backoff_seconds),
            "recovery_suggestion": strategy.recovery_suggestion,
            "error_context": context.to_dict()
        }
        
        # Log recovery decision
        self.logger.info(
            f"Error recovery for {context.trial_id}: {strategy.action.value} "
            f"(attempt {context.attempt_number}/{strategy.max_attempts})"
        )
        
        # Update recovery statistics
        self._update_recovery_stats(strategy.action.value)
        
        return strategy.action, recovery_data
    
    def handle_processing_error(self, error: Exception, trial_data: Dict, operation: str = "processing") -> Tuple[RecoveryAction, Dict[str, Any]]:
        """
        Handle general processing errors
        
        Args:
            error: The exception that occurred
            trial_data: Trial data being processed
            operation: Operation that failed
            
        Returns:
            Tuple of (recovery_action, recovery_data)
        """
        trial_id = trial_data.get('Trial_ID', 'unknown')
        
        # Create error context
        context = ErrorContext(
            error=error,
            error_type=APIErrorType.UNKNOWN,  # Processing errors are generally unknown type
            trial_id=trial_id,
            operation=operation,
            attempt_number=1
        )
        
        # Check circuit breaker for feature extraction
        circuit_breaker = self.circuit_breakers.get("feature_extraction")
        if circuit_breaker:
            try:
                # This will raise CircuitBreakerOpenError if circuit is open
                circuit_breaker.call(lambda: None)
            except CircuitBreakerOpenError:
                self.logger.warning(f"Feature extraction circuit breaker is open for {trial_id}")
                return RecoveryAction.GRACEFUL_DEGRADATION, self._get_graceful_degradation_response(context)
        
        # Determine recovery strategy based on error type
        if isinstance(error, (ValueError, KeyError, AttributeError)):
            # Data-related errors - use default response
            recovery_action = RecoveryAction.USE_DEFAULT
            recovery_data = {
                "strategy": "use_default",
                "default_response": self._get_default_trial_features(trial_id),
                "recovery_suggestion": "Data processing error, using default feature values",
                "error_context": context.to_dict()
            }
        elif isinstance(error, (MemoryError, OSError)):
            # System resource errors - fail fast
            recovery_action = RecoveryAction.FAIL_FAST
            recovery_data = {
                "strategy": "fail_fast",
                "recovery_suggestion": "System resource error, check available memory/disk space",
                "error_context": context.to_dict()
            }
        else:
            # Unknown processing error - retry once
            recovery_action = RecoveryAction.RETRY
            recovery_data = {
                "strategy": "retry",
                "max_attempts": 2,
                "recovery_suggestion": "Unknown processing error, retry once then use defaults",
                "error_context": context.to_dict()
            }
        
        self.logger.info(f"Processing error recovery for {trial_id}: {recovery_action.value}")
        self._update_recovery_stats(recovery_action.value)
        
        return recovery_action, recovery_data
    
    def should_retry(self, error: Exception, attempt: int, max_attempts: int = 3) -> bool:
        """
        Determine if an operation should be retried
        
        Args:
            error: The exception that occurred
            attempt: Current attempt number
            max_attempts: Maximum allowed attempts
            
        Returns:
            True if should retry, False otherwise
        """
        if attempt >= max_attempts:
            return False
        
        # Categorize error
        if isinstance(error, openai.APIError):
            error_type = self._categorize_openai_error(error)
        else:
            error_type = APIErrorType.UNKNOWN
        
        # Get strategy and check if retryable
        strategy = self.recovery_strategies.get(error_type, self.recovery_strategies[APIErrorType.UNKNOWN])
        
        return (
            strategy.action in [RecoveryAction.RETRY, RecoveryAction.RETRY_WITH_BACKOFF] and
            attempt < strategy.max_attempts
        )
    
    def get_default_response(self, error_type: APIErrorType, trial_id: str = "unknown") -> Dict[str, Any]:
        """
        Get default response for failed operations
        
        Args:
            error_type: Type of error that occurred
            trial_id: ID of the trial being processed
            
        Returns:
            Default response dictionary
        """
        strategy = self.recovery_strategies.get(error_type, self.recovery_strategies[APIErrorType.UNKNOWN])
        
        if strategy.default_response:
            response = strategy.default_response.copy()
            response["trial_id"] = trial_id
            response["error_type"] = error_type.value
            response["timestamp"] = datetime.now().isoformat()
            return response
        
        return self._get_default_trial_features(trial_id)
    
    def _categorize_openai_error(self, error: Exception) -> APIErrorType:
        """Categorize OpenAI API errors"""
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
        else:
            return APIErrorType.UNKNOWN
    
    def _get_default_trial_features(self, trial_id: str = "unknown") -> Dict[str, Any]:
        """Get default trial features for failed extractions"""
        return {
            "trial_id": trial_id,
            "trial_title": "Unknown",
            "phase": None,
            "study_design": None,
            "num_arms": None,
            "control_type": None,
            "blinding": None,
            "randomization": None,
            "is_multicenter": None,
            "intervention_category": None,
            "specific_interventions": [],
            "is_drug_trial": None,
            "route_of_administration": None,
            "disease_stage_requirement": None,
            "min_age": None,
            "max_age": None,
            "min_alsfrs_r_score": None,
            "primary_endpoint_category": None,
            "measures_alsfrs_r": None,
            "measures_survival": None,
            "complexity_score": 0,
            "enrollment_difficulty": 0,
            "processing_timestamp": datetime.now().isoformat(),
            "api_calls_used": 0,
            "processing_duration": 0.0,
            "extraction_errors": ["Default response due to processing failure"],
            "default_response": True
        }
    
    def _get_graceful_degradation_response(self, context: ErrorContext) -> Dict[str, Any]:
        """Get graceful degradation response when circuit breaker is open"""
        return {
            "strategy": "graceful_degradation",
            "default_response": self._get_default_trial_features(context.trial_id or "unknown"),
            "recovery_suggestion": "Service temporarily unavailable, using cached/default response",
            "circuit_breaker_state": "open",
            "error_context": context.to_dict()
        }
    
    def _update_error_stats(self, error_type: APIErrorType, operation: str) -> None:
        """Update error statistics"""
        with self._stats_lock:
            key = f"{error_type.value}_{operation}"
            self.error_stats[key] = self.error_stats.get(key, 0) + 1
    
    def _update_recovery_stats(self, recovery_action: str) -> None:
        """Update recovery statistics"""
        with self._stats_lock:
            self.recovery_stats[recovery_action] = self.recovery_stats.get(recovery_action, 0) + 1
    
    def get_circuit_breaker_status(self) -> Dict[str, Any]:
        """Get status of all circuit breakers"""
        return {
            name: breaker.get_state()
            for name, breaker in self.circuit_breakers.items()
        }
    
    def reset_circuit_breakers(self) -> None:
        """Reset all circuit breakers"""
        for name, breaker in self.circuit_breakers.items():
            breaker.reset()
            self.logger.info(f"Reset circuit breaker: {name}")
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """Get comprehensive error and recovery statistics"""
        with self._stats_lock:
            return {
                "error_counts": self.error_stats.copy(),
                "recovery_actions": self.recovery_stats.copy(),
                "circuit_breakers": self.get_circuit_breaker_status(),
                "total_errors": sum(self.error_stats.values()),
                "total_recoveries": sum(self.recovery_stats.values())
            }
    
    def export_error_report(self, filepath: str) -> None:
        """Export comprehensive error report to JSON file"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "statistics": self.get_error_statistics(),
            "recovery_strategies": {
                error_type.value: {
                    "action": strategy.action.value,
                    "max_attempts": strategy.max_attempts,
                    "backoff_multiplier": strategy.backoff_multiplier,
                    "max_backoff_seconds": strategy.max_backoff_seconds,
                    "recovery_suggestion": strategy.recovery_suggestion
                }
                for error_type, strategy in self.recovery_strategies.items()
            }
        }
        
        with open(filepath, 'w') as f:
            json.dump(report, f, indent=2)
        
        self.logger.info(f"Error report exported to {filepath}")


# Convenience functions for common error handling patterns
def with_error_recovery(recovery_manager: ErrorRecoveryManager, operation: str = "api_call"):
    """Decorator for automatic error recovery"""
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            max_attempts = 3
            attempt = 1
            
            while attempt <= max_attempts:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    # Create error context
                    context = ErrorContext(
                        error=e,
                        error_type=recovery_manager._categorize_openai_error(e) if isinstance(e, openai.APIError) else APIErrorType.UNKNOWN,
                        operation=operation,
                        attempt_number=attempt
                    )
                    
                    # Get recovery strategy
                    recovery_action, recovery_data = recovery_manager.handle_api_error(e, context)
                    
                    if recovery_action == RecoveryAction.FAIL_FAST:
                        raise
                    elif recovery_action == RecoveryAction.USE_DEFAULT:
                        default_response = recovery_data.get("default_response")
                        if default_response:
                            return default_response
                        else:
                            return recovery_manager.get_default_response(context.error_type)
                    elif recovery_action == RecoveryAction.GRACEFUL_DEGRADATION:
                        return recovery_data.get("default_response", {})
                    elif recovery_action in [RecoveryAction.RETRY, RecoveryAction.RETRY_WITH_BACKOFF]:
                        if attempt >= max_attempts:
                            # Final attempt failed, use default
                            return recovery_manager.get_default_response(context.error_type)
                        
                        # Wait before retry
                        if recovery_action == RecoveryAction.RETRY_WITH_BACKOFF:
                            backoff_time = recovery_data.get("backoff_seconds", 1.0)
                            time.sleep(backoff_time)
                        
                        attempt += 1
                        continue
                    else:
                        raise
            
            # Should not reach here, but return default as fallback
            return recovery_manager.get_default_response(APIErrorType.UNKNOWN)
        
        return wrapper
    return decorator


if __name__ == "__main__":
    # Example usage and testing
    logging.basicConfig(level=logging.INFO)
    
    # Create error recovery manager
    recovery_manager = ErrorRecoveryManager()
    
    # Test circuit breaker
    print("Testing circuit breaker...")
    api_breaker = recovery_manager.circuit_breakers["api_calls"]
    
    # Simulate failures to trigger circuit breaker
    for i in range(6):
        try:
            api_breaker.call(lambda: exec('raise openai.APIConnectionError("Test error")'))
        except:
            print(f"Failure {i+1} handled")
    
    print(f"Circuit breaker state: {api_breaker.get_state()}")
    
    # Test error handling
    print("\nTesting error recovery...")
    try:
        raise openai.RateLimitError("Rate limit exceeded")
    except Exception as e:
        context = ErrorContext(
            error=e,
            error_type=APIErrorType.RATE_LIMIT,
            trial_id="test_001",
            operation="feature_extraction"
        )
        
        action, data = recovery_manager.handle_api_error(e, context)
        print(f"Recovery action: {action.value}")
        print(f"Recovery data: {data}")
    
    # Print statistics
    print(f"\nError statistics: {recovery_manager.get_error_statistics()}")