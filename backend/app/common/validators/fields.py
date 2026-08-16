"""Small declarative request validator (no external schema dependency)."""
import re
from email_validator import EmailNotValidError, validate_email

from app.common.exceptions.errors import ValidationError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_payload(data, schema: dict, partial: bool = False) -> dict:
    """Validate and normalize a JSON body against a field schema.

    Each field spec: required, type, enum, max_length, min_length, email,
    nullable, default, pattern.
    """
    data = data or {}
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object")
    errors: dict[str, list[str]] = {}
    cleaned: dict = {}

    for field, spec in schema.items():
        present = field in data and data[field] is not None
        if not present:
            if spec.get("required") and not partial:
                errors.setdefault(field, []).append("This field is required.")
            elif "default" in spec and not partial:
                cleaned[field] = spec["default"]
            continue
        value = data[field]
        if value is None:
            if spec.get("nullable", False):
                cleaned[field] = None
            else:
                errors.setdefault(field, []).append("This field cannot be null.")
            continue
        expected = spec.get("type", str)
        if expected is bool:
            if not isinstance(value, bool):
                errors.setdefault(field, []).append("Must be true or false.")
                continue
        elif expected is int:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
                errors.setdefault(field, []).append("Must be an integer.")
                continue
            value = int(value)
        elif expected is float:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.setdefault(field, []).append("Must be a number.")
                continue
            value = float(value)
        elif expected is list:
            if not isinstance(value, list):
                errors.setdefault(field, []).append("Must be a list.")
                continue
        elif expected is dict:
            if not isinstance(value, dict):
                errors.setdefault(field, []).append("Must be an object.")
                continue
        else:
            if not isinstance(value, str):
                errors.setdefault(field, []).append("Must be a string.")
                continue
            value = value.strip()
        if expected is str:
            if spec.get("min_length") and len(value) < spec["min_length"]:
                errors.setdefault(field, []).append(f"Must be at least {spec['min_length']} characters.")
            if spec.get("max_length") and len(value) > spec["max_length"]:
                errors.setdefault(field, []).append(f"Must be at most {spec['max_length']} characters.")
            if spec.get("email"):
                try:
                    value = validate_email(value, check_deliverability=False).normalized
                except EmailNotValidError:
                    errors.setdefault(field, []).append("Must be a valid email address.")
            if spec.get("pattern") and not re.match(spec["pattern"], value):
                errors.setdefault(field, []).append(spec.get("pattern_message", "Invalid format."))
        if spec.get("enum") and value not in spec["enum"]:
            errors.setdefault(field, []).append(f"Must be one of: {', '.join(map(str, spec['enum']))}.")
        cleaned[field] = value

    if errors:
        raise ValidationError("Request validation failed", errors)
    return cleaned


def parse_uuid(value, field="id"):
    if not value or not re.match(r"^[0-9a-fA-F-]{36}$", str(value)):
        raise ValidationError("Invalid identifier", {field: ["Must be a valid UUID."]})
    return str(value)
