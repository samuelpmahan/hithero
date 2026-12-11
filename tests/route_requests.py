"""Well-formed requests for any route, built from its signature.

Used by tests/test_security_invariants.py so that each probe reaches the
route's access check instead of stopping at 422 (missing field)."""
import re
import typing

from fastapi import UploadFile
from fastapi.params import File as FileParam, Form as FormParam
from fastapi.routing import APIRoute
from pydantic import BaseModel

PATH_VALUES = {"user_email": "nobody@example.com", "email": "nobody@example.com", "name": "profile-reminders", "state_code": "ZZ", "url_id": "nobody", "token": "nope",
               "state": "Illinois", "county": "Sangamon", "district": "Springfield District"}
TINY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d00000000"
    "49454e44ae426082")


def _dummy(annotation):
    origin = typing.get_origin(annotation)
    if origin is typing.Union or str(origin) == "<class 'types.UnionType'>":
        args = [a for a in typing.get_args(annotation) if a is not type(None)]
        return _dummy(args[0]) if args else None
    if origin in (list, tuple, set):
        return []
    if isinstance(annotation, type):
        if issubclass(annotation, bool):
            return True
        if issubclass(annotation, int):
            return 1
        if issubclass(annotation, float):
            return 1.0
        if issubclass(annotation, BaseModel):
            return {name: _dummy(f.annotation) for name, f in annotation.model_fields.items() if f.is_required()}
    return "probe@example.com"


def _flat_params(dependant, kind):
    params = list(getattr(dependant, kind))
    for sub in dependant.dependencies:
        params += _flat_params(sub, kind)
    return params


def fake_request(route: APIRoute) -> dict:
    """kwargs for TestClient.request(method, **kwargs) (url included)."""
    def path_value(m):
        name = m.group(1)
        return PATH_VALUES.get(name, "1")
    kwargs = {"url": re.sub(r"\{(\w+)(?::\w+)?\}", path_value, route.path)}
    query = {p.name: _dummy(p.field_info.annotation) for p in _flat_params(route.dependant, "query_params")
             if p.field_info.is_required()}
    if query:
        kwargs["params"] = query
    body = _flat_params(route.dependant, "body_params")
    data, files, json_body = {}, {}, None
    for p in body:
        info = p.field_info
        if isinstance(info, FileParam) or info.annotation is UploadFile:
            files[p.alias] = ("probe.png", TINY_PNG, "image/png")
        elif isinstance(info, FormParam):
            if info.is_required():
                data[p.alias] = _dummy(info.annotation)
        else:
            value = _dummy(info.annotation)
            json_body = value if len(body) == 1 else {**(json_body or {}), p.alias: value}
    if files:
        kwargs["files"] = files
    if data:
        kwargs["data"] = {k: str(v) for k, v in data.items()}
    if json_body is not None:
        kwargs["json"] = json_body
    return kwargs
