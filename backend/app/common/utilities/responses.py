"""Consistent API response envelope."""
from flask import jsonify


def ok(data=None, message="OK", meta=None, status=200):
    return jsonify({"success": True, "message": message, "data": data, "meta": meta}), status


def fail(message, errors=None, status=400, code=None):
    body = {"success": False, "message": message, "data": None, "meta": None}
    if errors:
        body["errors"] = errors
    if code:
        body["code"] = code
    return jsonify(body), status


def serializer(instance, fields):
    """Serialize attributes safely; accepts callables for computed fields."""
    out = {}
    for name, source in fields.items():
        value = source(instance) if callable(source) else getattr(instance, name, None)
        out[name] = value
    return out
