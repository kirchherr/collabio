"""Bind both registry aliases and the attestation subject to one tested local image."""

import os
import re
import subprocess
import sys
from pathlib import Path


def docker(*args: str) -> str:
    return subprocess.check_output(["docker", *args], text=True).strip()


def push(tested: str, reference: str) -> str:
    docker("tag", tested, reference)
    receipt = docker("push", reference)
    digests = re.findall(r"\bdigest: (sha256:[0-9a-f]{64})\b", receipt)
    if len(digests) != 1:
        raise ValueError("Missing or ambiguous registry digest")
    return digests[0]


def publish(image: str, repository: str, tag: str, revision: str) -> str:
    tested = docker("image", "inspect", "--format", "{{.Id}}", image)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", tested):
        raise ValueError("Invalid local image identity")
    digest = push(tested, f"{repository}:sha-{revision}")
    immutable = f"{repository}@{digest}"
    docker("pull", immutable)
    if docker("image", "inspect", "--format", "{{.Id}}", immutable) != tested:
        raise ValueError("Registry image differs from tested image")
    if push(tested, f"{repository}:{tag}") != digest:
        raise ValueError("Inconsistent registry digest")
    return immutable


if __name__ == "__main__":
    image, repository, path = sys.argv[1:]
    subject = publish(image, repository, os.environ["GITHUB_REF_NAME"], os.environ["GITHUB_SHA"])
    Path(path).write_text(subject + "\n", encoding="utf-8")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as result:
        result.write(f"digest={subject.split('@')[1]}\n")
