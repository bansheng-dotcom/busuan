# -*- coding: utf-8 -*-
"""极简 JSON Schema 校验器（只支持本项目 schema 用到的子集，零三方依赖）。

支持：type / required / properties / items / enum / pattern / minLength / minItems。
不支持：$ref、oneOf、allOf、if-then、format —— 用不到就不假装支持。

用法：
  from util import schema_lite
  schema_lite.validate(payload, schema)  -> 返回 [(路径, 原因)]
"""
import re

_TYPES = {
    "object": dict, "array": list, "string": str,
    "integer": int, "number": (int, float), "boolean": bool,
}


def _type_ok(val, t):
    if t == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if t == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if t == "boolean":
        return isinstance(val, bool)
    return isinstance(val, _TYPES.get(t, object))


def validate(val, schema, path="$"):
    """返回问题列表 [(path, reason)]；空列表表示通过。"""
    errors = []
    if not isinstance(schema, dict):
        return errors

    t = schema.get("type")
    if t and not _type_ok(val, t):
        errors.append((path, f"类型应为 {t}，实为 {type(val).__name__}"))
        return errors

    if "enum" in schema and val not in schema["enum"]:
        errors.append((path, f"取值「{val}」不在枚举 {schema['enum']}"))

    if isinstance(val, str):
        if "minLength" in schema and len(val) < schema["minLength"]:
            errors.append((path, f"长度 {len(val)} < minLength {schema['minLength']}"))
        if "pattern" in schema and not re.search(schema["pattern"], val):
            errors.append((path, f"「{val}」不匹配 {schema['pattern']}"))

    if isinstance(val, dict):
        for k in schema.get("required", []):
            if k not in val:
                errors.append((path, f"缺必填字段 {k}"))
        for k, sub in (schema.get("properties") or {}).items():
            if k in val:
                errors.extend(validate(val[k], sub, f"{path}.{k}"))

    if isinstance(val, list):
        if "minItems" in schema and len(val) < schema["minItems"]:
            errors.append((path, f"元素数 {len(val)} < minItems {schema['minItems']}"))
        item_schema = schema.get("items")
        if item_schema:
            for i, x in enumerate(val):
                errors.extend(validate(x, item_schema, f"{path}[{i}]"))

    return errors
