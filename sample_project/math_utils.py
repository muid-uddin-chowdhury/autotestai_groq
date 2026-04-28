"""
math_utils.py - Sample Python module for AutoTestAI demonstration.
"""

from typing import List


def add(a: float, b: float) -> float:
    """Return the sum of a and b."""
    return a + b


def subtract(a: float, b: float) -> float:
    """Return a minus b."""
    return a - b


def multiply(a: float, b: float) -> float:
    """Return the product of a and b."""
    return a * b


def divide(a: float, b: float) -> float:
    """Divide a by b. Raises ValueError if b is zero."""
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b


def factorial(n: int) -> int:
    """
    Compute n! Returns 1 for n=0.
    Raises TypeError if n is not int.
    Raises ValueError if n < 0.
    """
    if not isinstance(n, int):
        raise TypeError(f"n must be an integer, got {type(n).__name__}")
    if n < 0:
        raise ValueError(f"n must be non-negative, got {n}")
    if n == 0 or n == 1:
        return 1
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result


def is_prime(n: int) -> bool:
    """Return True if n is prime. Raises ValueError if n < 2."""
    if n < 2:
        raise ValueError(f"n must be >= 2, got {n}")
    if n == 2:
        return True
    if n % 2 == 0:
        return False
    for i in range(3, int(n ** 0.5) + 1, 2):
        if n % i == 0:
            return False
    return True


def clamp(value: float, min_val: float, max_val: float) -> float:
    """Clamp value to [min_val, max_val]. Raises ValueError if min_val > max_val."""
    if min_val > max_val:
        raise ValueError(f"min_val ({min_val}) must be <= max_val ({max_val})")
    if value < min_val:
        return min_val
    if value > max_val:
        return max_val
    return value


def reverse_string(s: str) -> str:
    """Return reverse of string s. Raises TypeError if not a string."""
    if not isinstance(s, str):
        raise TypeError(f"Expected str, got {type(s).__name__}")
    return s[::-1]


def count_vowels(s: str) -> int:
    """Count vowels (a e i o u) in string s, case-insensitive."""
    return sum(1 for ch in s.lower() if ch in "aeiou")


def is_palindrome(s: str) -> bool:
    """Return True if s is a palindrome (ignoring case and non-alphanumeric)."""
    cleaned = "".join(ch.lower() for ch in s if ch.isalnum())
    return cleaned == cleaned[::-1]


def truncate(s: str, max_length: int, suffix: str = "...") -> str:
    """
    Truncate s to max_length chars, appending suffix if truncated.
    Raises ValueError if max_length < len(suffix).
    """
    if max_length < len(suffix):
        raise ValueError(f"max_length ({max_length}) must be >= len(suffix) ({len(suffix)})")
    if len(s) <= max_length:
        return s
    return s[:max_length - len(suffix)] + suffix


def average(numbers: List[float]) -> float:
    """Compute arithmetic mean. Raises ValueError if list is empty."""
    if not numbers:
        raise ValueError("Cannot compute average of empty list")
    return sum(numbers) / len(numbers)


def flatten(nested: list) -> list:
    """Flatten a list of lists one level deep."""
    result = []
    for item in nested:
        if isinstance(item, list):
            result.extend(item)
        else:
            result.append(item)
    return result
