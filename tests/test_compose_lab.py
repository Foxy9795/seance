import pytest
import yaml

from seance.compose_lab import ComposeLabError, SAMPLE, convert, verify


def test_demo_generates_internal_compose_and_verifies():
    result = convert(SAMPLE)
    document = yaml.safe_load(result["artifact"])
    assert document == {"services": {"sample-web": {
        "image": "nginx:1.27-alpine", "environment": {"SITE_MODE": "demo"}, "expose": [80],
    }}}
    assert result["verified"] and all(check["passed"] for check in result["checks"])
    assert "Structural only" in result["verification_scope"]


def test_service_alias_does_not_publish_ports():
    changed = SAMPLE.replace("kind: Service\nmetadata:\n  name: sample-web",
                             "kind: Service\nmetadata:\n  name: web-internal")
    compose = yaml.safe_load(convert(changed)["artifact"])["services"]["sample-web"]
    assert compose["networks"] == {"default": {"aliases": ["web-internal"]}}
    assert "ports" not in compose


def test_no_service_and_explicit_entrypoint_and_args():
    dep = SAMPLE.split("---")[0].replace("          ports:", "          command: [nginx]\n          args: ['-g', 'daemon off;']\n          ports:")
    compose = yaml.safe_load(convert(dep)["artifact"])["services"]["sample-web"]
    assert compose["entrypoint"] == ["nginx"]
    assert compose["command"] == ["-g", "daemon off;"]
    assert "networks" not in compose


@pytest.mark.parametrize(("before", "after"), [
    ("replicas: 1", "replicas: true"),
    ("replicas: 1", "replicas: 2"),
    ("replicas: 1", "replicas: 1\n  replicas: 2"),
    ("replicas: 1", "replicas: &count 1"),
    ("value: demo", "valueFrom: {secretKeyRef: {name: creds, key: password}}"),
    ("value: demo", "value: $(UNSAFE)"),
    ("SITE_MODE", "DB_PASSWORD"),
    ("value: demo", "value: 'https://alice:secret@example.com/'"),
    ("name: sample-web\nspec:", "name: sample-web\n  annotations: {example: value}\nspec:"),
    ("containers:", "initContainers: []\n      containers:"),
    ("          ports:", "          readinessProbe: {}\n          ports:"),
    ("          ports:", "          command: [nginx]\n          args: []\n          ports:"),
    ("          ports:", "          command: [nginx]\n          ports:"),
    ("type: ClusterIP", "type: NodePort"),
    ("selector: {app: sample-web}", "selector: {app: something-else}"),
    ("targetPort: 80", "targetPort: http"),
    ("targetPort: 80", "targetPort: 8080"),
    ("- port: 80", "- port: 8080"),
    ("nginx:1.27-alpine", "nginx:latest"),
    ("nginx:1.27-alpine", "nginx"),
])
def test_unmodeled_or_sensitive_inputs_fail_closed(before, after):
    with pytest.raises(ComposeLabError):
        convert(SAMPLE.replace(before, after))


def test_duplicate_yaml_error_does_not_echo_user_value():
    manifest = SAMPLE.replace("replicas: 1", "replicas: 1\n  replicas: 'secret-note-123'")
    with pytest.raises(ComposeLabError, match="Duplicate YAML keys") as exc:
        convert(manifest)
    assert "secret-note-123" not in str(exc.value)


def test_verify_accepts_reformatted_yaml_but_not_tampered_mapping():
    artifact = convert(SAMPLE)["artifact"]
    assert verify(SAMPLE, yaml.safe_dump(yaml.safe_load(artifact), sort_keys=True))["verified"]
    for other in (artifact.replace("1.27-alpine", "1.28-alpine"), artifact + "    ports: ['80:80']\n",
                  artifact.replace("SITE_MODE: demo", "SITE_MODE: 2026-01-01")):
        assert not verify(SAMPLE, other)["verified"]
