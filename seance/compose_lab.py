"""Translate a deliberately small Kubernetes subset into internal-only Compose."""
from __future__ import annotations

import re

import yaml


class ComposeLabError(ValueError):
    """The manifest cannot be safely mapped to the supported Compose subset."""


SAMPLE = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: sample-web
spec:
  replicas: 1
  selector:
    matchLabels: {app: sample-web}
  template:
    metadata:
      labels: {app: sample-web}
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          env:
            - name: SITE_MODE
              value: demo
---
apiVersion: v1
kind: Service
metadata:
  name: sample-web
spec:
  type: ClusterIP
  selector: {app: sample-web}
  ports:
    - port: 80
      targetPort: 80
"""
_MAX_INPUT = 64 * 1024
_NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_SECRET_NAME = re.compile(r"PASSWORD|PASSWD|TOKEN|SECRET|PRIVATE.?KEY|API.?KEY|CREDENTIAL|AUTHORIZATION|COOKIE|CONNECTION.?STRING", re.I)
_SECRET_TEXT = re.compile(r"BEGIN (?:[A-Z]+ )?PRIVATE KEY|(?:https?|postgres(?:ql)?|mysql|redis|mongodb(?:\+srv)?)://[^/\s:@]+:[^/\s@]+@|(?:sk|ghp|github_pat|xox[baprs])[-_][A-Za-z0-9_-]{12,}|(?:AKIA|ASIA)[A-Z0-9]{16}", re.I)
_REPO = r"[a-z0-9]+(?:[._-][a-z0-9]+)*"
_IMAGE = re.compile(rf"(?:[a-z0-9]+(?:[.-][a-z0-9]+)*(?::[0-9]{{1,5}})?/)?(?:{_REPO}/)*{_REPO}(?::[A-Za-z0-9_][A-Za-z0-9_.-]{{0,127}}|@sha256:[0-9a-f]{{64}})")


class _StrictLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        values = {}
        for k, v in node.value:
            key = self.construct_object(k, deep=deep)
            if not isinstance(key, str) or key == "<<":
                raise ComposeLabError("YAML keys must be plain strings; merges are not supported.")
            if key in values:
                raise ComposeLabError("Duplicate YAML keys are not supported.")
            values[key] = self.construct_object(v, deep=deep)
        return values


def _documents(text):
    if not isinstance(text, str) or not text.strip():
        raise ComposeLabError("Paste a Kubernetes Deployment manifest first.")
    if len(text.encode("utf-8", errors="replace")) > _MAX_INPUT:
        raise ComposeLabError("Manifest exceeds the 64 KiB limit.")
    if _SECRET_TEXT.search(text):
        raise ComposeLabError("The input may contain credentials. Remove them before converting.")
    try:
        if any(isinstance(t, (yaml.AliasToken, yaml.AnchorToken, yaml.TagToken)) for t in yaml.scan(text)):
            raise ComposeLabError("YAML aliases, anchors, and explicit tags are not supported.")
        return list(yaml.load_all(text, Loader=_StrictLoader))
    except (yaml.YAMLError, UnicodeError, RecursionError) as exc:
        raise ComposeLabError("Invalid or excessively nested YAML.") from exc


def _mapping(value, where, allowed, required=()):
    if not isinstance(value, dict):
        raise ComposeLabError(f"{where} must be a mapping.")
    if value.keys() - set(allowed.split()):
        raise ComposeLabError(f"{where} contains an unsupported field.")
    if any(key not in value for key in required):
        raise ComposeLabError(f"{where} is missing a required field.")
    return value


def _list(value, where, *, limit, minimum=0):
    if not isinstance(value, list) or not minimum <= len(value) <= limit:
        raise ComposeLabError(f"{where} must have {minimum} to {limit} entries.")
    return value


def _string(value, where, pattern=None, *, empty=False):
    if not isinstance(value, str) or (not value and not empty) or len(value) > 256:
        raise ComposeLabError(f"{where} must be a string of at most 256 characters.")
    if "$" in value or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ComposeLabError(f"{where} cannot use interpolation or control characters.")
    if _SECRET_TEXT.search(value) or (pattern is not None and not pattern.fullmatch(value)):
        raise ComposeLabError(f"{where} has an unsupported value.")
    return value


def _port(value, where):
    if type(value) is not int or not 1 <= value <= 65535:
        raise ComposeLabError(f"{where} must be a numeric port from 1 to 65535.")
    return value


def _labels(value, where):
    if not isinstance(value, dict) or not 1 <= len(value) <= 32:
        raise ComposeLabError(f"{where} must have 1 to 32 label entries.")
    for key, label in value.items():
        _string(key, where)
        _string(label, where, empty=True)
    return value


def _metadata(value, where):
    meta = _mapping(value, where, "name labels", ("name",))
    if "labels" in meta:
        _labels(meta["labels"], where + " labels")
    return _string(meta["name"], where + " name", _NAME)


def _container(value):
    c = _mapping(value, "Container", "name image command args env ports", ("name", "image"))
    _string(c["name"], "Container name", _NAME)
    image = _string(c["image"], "Container image", _IMAGE)
    if "@sha256:" not in image and (":" not in image.rsplit("/", 1)[-1] or image.endswith(":latest")):
        raise ComposeLabError("Use an explicit non-latest image tag or a SHA-256 digest.")
    result = {"image": image}
    if "command" in c:
        if "args" not in c:
            raise ComposeLabError("Specify args explicitly when overriding the container command.")
        result["entrypoint"] = [_string(s, "Command element", empty=i > 0) for i, s in enumerate(
            _list(c["command"], "Container command", limit=32, minimum=1)
        )]
    if "args" in c:
        result["command"] = [_string(s, "Argument", empty=True) for s in _list(c["args"], "Container args", limit=32, minimum=1)]
    if "env" in c:
        env = {}
        for item in _list(c["env"], "Container environment", limit=48):
            e = _mapping(item, "Environment entry", "name value", ("name", "value"))
            name = _string(e["name"], "Environment variable name", _ENV_NAME)
            if _SECRET_NAME.search(name):
                raise ComposeLabError("Credential-like environment variable names are not supported.")
            if name in env:
                raise ComposeLabError("Duplicate environment variable names are not supported.")
            env[name] = _string(e["value"], "Environment variable value", empty=True)
        if env:
            result["environment"] = env
    ports = set()
    if "ports" in c:
        for item in _list(c["ports"], "Container ports", limit=32):
            p = _mapping(item, "Container port", "containerPort protocol", ("containerPort",))
            if p.get("protocol", "TCP") != "TCP":
                raise ComposeLabError("Only TCP ports are supported.")
            number = _port(p["containerPort"], "Container port")
            if number in ports:
                raise ComposeLabError("Duplicate container ports are not supported.")
            ports.add(number)
    if ports:
        result["expose"] = sorted(ports)
    return result, ports


def _deployment(doc):
    name = _metadata(doc["metadata"], "Deployment metadata")
    s = _mapping(doc["spec"], "Deployment spec", "replicas selector template", ("selector", "template"))
    if type(s.get("replicas", 1)) is not int or s.get("replicas", 1) != 1:
        raise ComposeLabError("Only a single replica is supported.")
    sel = _mapping(s["selector"], "Deployment selector", "matchLabels", ("matchLabels",))
    t = _mapping(s["template"], "Pod template", "metadata spec", ("metadata", "spec"))
    m = _mapping(t["metadata"], "Pod template metadata", "labels", ("labels",))
    pod_labels = _labels(m["labels"], "Pod template labels")
    if not _labels(sel["matchLabels"], "Deployment selector labels").items() <= pod_labels.items():
        raise ComposeLabError("Deployment selector does not match the pod template labels.")
    pod = _mapping(t["spec"], "Pod spec", "containers", ("containers",))
    c = _list(pod["containers"], "Pod containers", limit=1, minimum=1)
    service, ports = _container(c[0])
    return name, service, ports, pod_labels


def _service(doc, pod_labels, declared):
    alias = _metadata(doc["metadata"], "Service metadata")
    s = _mapping(doc["spec"], "Service spec", "type selector ports", ("selector", "ports"))
    if s.get("type", "ClusterIP") != "ClusterIP":
        raise ComposeLabError("Only an internal ClusterIP Service is supported.")
    if not _labels(s["selector"], "Service selector").items() <= pod_labels.items():
        raise ComposeLabError("Service selector does not match the Deployment's pod labels.")
    ports = set()
    for item in _list(s["ports"], "Service ports", limit=32, minimum=1):
        p = _mapping(item, "Service port", "name port targetPort protocol", ("port",))
        if "name" in p:
            _string(p["name"], "Service port name", _NAME)
        if p.get("protocol", "TCP") != "TCP":
            raise ComposeLabError("Only TCP ports are supported.")
        exposed = _port(p["port"], "Service port")
        target = _port(p.get("targetPort", exposed), "Service targetPort")
        if exposed != target or target not in declared:
            raise ComposeLabError("The Service port must equal a declared numeric container port. Compose cannot remap an internal alias.")
        if exposed in ports:
            raise ComposeLabError("Duplicate Service ports are not supported.")
        ports.add(exposed)
    return alias


def _model(manifest):
    docs = _documents(manifest)
    if not 1 <= len(docs) <= 2:
        raise ComposeLabError("Use one Deployment and, optionally, one matching ClusterIP Service.")
    dep, svc = None, None
    for doc in docs:
        d = _mapping(doc, "Kubernetes document", "apiVersion kind metadata spec", ("apiVersion", "kind", "metadata", "spec"))
        if d["apiVersion"] == "apps/v1" and d["kind"] == "Deployment" and dep is None:
            dep = d
        elif d["apiVersion"] == "v1" and d["kind"] == "Service" and svc is None:
            svc = d
        else:
            raise ComposeLabError("Only one apps/v1 Deployment and one v1 Service are supported.")
    if dep is None:
        raise ComposeLabError("The manifest must contain an apps/v1 Deployment.")
    name, container, ports, labels = _deployment(dep)
    # Docker network aliases resolve by name only; no Kubernetes virtual IP or port remapping is recreated.
    alias = _service(svc, labels, ports) if svc is not None else None
    if alias is not None and alias != name:
        container["networks"] = {"default": {"aliases": [alias]}}
    return {"services": {name: container}}


def comparison_models(manifest: str, artifact: str):
    """Return bounded parsed structures for side-by-side review."""
    expected = _model(manifest)
    docs = _documents(artifact)
    if len(docs) != 1 or type(docs[0]) is not dict:
        raise ComposeLabError("Enter one Docker Compose mapping.")
    from .format_lab import _validate

    _validate(docs[0])
    return expected, docs[0]


def verify(manifest: str, artifact: str) -> dict:
    """Compare Compose YAML structurally against the conservative mapping; never deploy."""
    expected = _model(manifest)
    docs = _documents(artifact)
    # JSON serialization is strict about booleans vs numbers (Python's == is not).
    import json

    try:
        comparable = len(docs) == 1 and json.dumps(docs[0], sort_keys=True) == json.dumps(expected, sort_keys=True)
    except (ValueError, TypeError, RecursionError):
        comparable = False
    actual = docs[0].get("services", {}) if len(docs) == 1 and isinstance(docs[0], dict) else None
    internal_only = isinstance(actual, dict) and bool(actual) and all(
        isinstance(s, dict) and "ports" not in s and "network_mode" not in s for s in actual.values()
    )
    checks = [
        {"label": "Manifest belongs to the supported Kubernetes subset", "passed": True},
        {"label": "Compose YAML matches the expected mapping", "passed": comparable},
        {"label": "No host ports or shared host networking", "passed": internal_only},
    ]
    return {"verified": comparable, "checks": checks, "verification_scope": "Structural only; Docker and Kubernetes were not run."}


def convert(manifest: str) -> dict:
    """Return a Compose artifact and structural verification, with no external I/O."""
    model = _model(manifest)
    artifact = yaml.safe_dump(model, sort_keys=False, allow_unicode=True)
    result = verify(manifest, artifact)
    return {"artifact": artifact, **result, "warnings": [
        "No host ports are published. Container names resolve only within the Compose project.",
        "Kubernetes scheduling, rollout, network policy, and implicit cluster behavior are not reproduced.",
    ]}
