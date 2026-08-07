'''
Schema Validator — 零依赖的 JSON Schema 校验器

支持的约束：type / properties / required / items / enum / minItems / additionalProperties

错误以结构化元组 (code, data) 返回，由调用方通过 i18n 转换为用户可读字符串。
'''

import json


def validate(data: dict, schema: dict) -> list[tuple[str, dict]]:
    """校验 data 是否符合 schema。

    Returns:
        错误列表，每个元素为 (code, data) 元组。空列表表示通过。

    Error codes:
        expected_type    — {path, expected, got}
        unknown_property — {path, key}
        not_in_enum      — {path, value, allowed}
        missing_required  — {path, field}
        array_min_items   — {path, min, got}
    """
    errors: list[tuple[str, dict]] = []
    _validate_object(data, schema, "$", errors)
    return errors


def format_error(code: str, data: dict, t_fn) -> str:
    """将结构化错误转为用户可读字符串（由 validate 命令调用）。

    *t_fn* 是 i18n 翻译函数 `t()`。
    """
    path = data.get("path", "$")

    if code == "expected_type":
        expected = t_fn("type." + data["expected"])
        got = t_fn("type." + data["got"])
        return t_fn("validate.expected_type", path=path, expected=expected, got=got)

    if code == "unknown_property":
        return t_fn("validate.unknown_property", path=path, key=data["key"])

    if code == "not_in_enum":
        return t_fn("validate.not_in_enum",
                    path=path, value=data["value"], allowed=data["allowed"])

    if code == "missing_required":
        return t_fn("validate.missing_required",
                    path=path, field=data["field"])

    if code == "array_min_items":
        return t_fn("validate.array_min_items",
                    path=path, min=data["min"], got=data["got"])

    return f"{path}: {code}"


# ---- 内部实现 ----

def _type_name(value) -> str:
    """返回值的类型名（Schema 层面的类型名）。"""
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if value is None:
        return "null"
    return type(value).__name__


def _repr(value) -> str:
    if isinstance(value, str):
        return "'" + value + "'"
    return json.dumps(value, ensure_ascii=False)


def _validate_object(data, schema, path, errors):
    if not isinstance(data, dict):
        errors.append(("expected_type",
                       {"path": path, "expected": "object", "got": _type_name(data)}))
        return

    schema_type = schema.get("type", "object")
    if schema_type != "object":
        errors.append(("expected_type",
                       {"path": path, "expected": schema_type, "got": "object"}))
        return

    # additionalProperties
    if not schema.get("additionalProperties", True):
        known = set(schema.get("properties", {}).keys())
        for key in data:
            if key not in known:
                errors.append(("unknown_property", {"path": path, "key": key}))

    # properties
    for prop_name, prop_schema in schema.get("properties", {}).items():
        cur = "{}.{}".format(path, prop_name)

        if prop_name in data:
            value = data[prop_name]
            pt = prop_schema.get("type")

            if pt == "object":
                _validate_object(value, prop_schema, cur, errors)
            elif pt == "array":
                _validate_array(value, prop_schema, cur, errors)
            elif pt == "boolean":
                if not isinstance(value, bool):
                    errors.append(("expected_type",
                                   {"path": cur, "expected": "boolean", "got": _type_name(value)}))
            elif pt == "string":
                if not isinstance(value, str):
                    errors.append(("expected_type",
                                   {"path": cur, "expected": "string", "got": _type_name(value)}))

            # enum
            allowed = prop_schema.get("enum")
            if allowed is not None and value not in allowed:
                errors.append(("not_in_enum", {
                    "path": cur,
                    "value": _repr(value),
                    "allowed": ", ".join(repr(v) for v in allowed),
                }))

    # required
    for req in schema.get("required", []):
        if req not in data:
            errors.append(("missing_required", {"path": path, "field": req}))


def _validate_array(data, schema, path, errors):
    if not isinstance(data, list):
        errors.append(("expected_type",
                       {"path": path, "expected": "array", "got": _type_name(data)}))
        return

    min_items = schema.get("minItems", 0)
    if len(data) < min_items:
        errors.append(("array_min_items",
                       {"path": path, "min": min_items, "got": len(data)}))

    item_schema = schema.get("items")
    if item_schema is None:
        return

    for i, item in enumerate(data):
        cur = "{}[{}]".format(path, i)
        it = item_schema.get("type")

        if it == "object":
            _validate_object(item, item_schema, cur, errors)
        elif it == "string":
            if not isinstance(item, str):
                errors.append(("expected_type",
                               {"path": cur, "expected": "string", "got": _type_name(item)}))
