"""Check live GitHub environment protection before requesting and after receiving approval."""

import hashlib
import json
import subprocess
import sys


def fingerprint(name: str, environment: dict, policies: dict) -> str:
    if name not in {"staging", "production"} or environment.get("name") != name or not environment.get("id"):
        raise ValueError("Missing or unexpected promotion environment")
    if environment.get("can_admins_bypass") is True:
        raise ValueError("Administrator bypass enabled")
    rules = [rule for rule in environment.get("protection_rules", []) if rule["type"] == "required_reviewers"]
    if len(rules) != 1 or rules[0].get("prevent_self_review") is not True:
        raise ValueError("Independent review required")
    reviewers = sorted((item["type"], item["reviewer"]["id"]) for item in rules[0]["reviewers"])
    if not reviewers or any(kind not in {"User", "Team"} or not identity for kind, identity in reviewers):
        raise ValueError("Missing reviewers")
    deployment = environment.get("deployment_branch_policy") or {}
    if deployment.get("custom_branch_policies") is not True or deployment.get("protected_branches") is not False:
        raise ValueError("Explicit main branch restriction required")
    branches = policies.get("branch_policies", [])
    if policies.get("total_count") != 1 or len(branches) != 1:
        raise ValueError("Exactly one branch restriction required")
    if branches[0].get("name") != "main" or branches[0].get("type") != "branch":
        raise ValueError("Only main may promote")
    snapshot = [name, environment["id"], rules[0]["id"], reviewers, branches[0]["id"], environment.get("updated_at")]
    return hashlib.sha256(json.dumps(snapshot, separators=(",", ":")).encode()).hexdigest()


def check(name: str) -> str:
    if name not in {"staging", "production"}:
        raise ValueError("Invalid environment")
    url = f"repos/{{owner}}/{{repo}}/environments/{name}"
    environment = json.loads(subprocess.check_output(["gh", "api", url], timeout=30))
    policies = json.loads(subprocess.check_output(["gh", "api", f"{url}/deployment-branch-policies"], timeout=30))
    return fingerprint(name, environment, policies)


if __name__ == "__main__":
    print(check(sys.argv[1]))
