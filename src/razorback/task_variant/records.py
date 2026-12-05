"""Wire records for the caller's independent trust root and the producer's claims."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(min_length=1)]
SHA = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Image = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
Platform = Annotated[str, StringConstraints(pattern=r"^linux/[a-z0-9_]+(/[a-z0-9]+)?$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Pin(Record):
    path: Text
    sha256: SHA


class CatalogPin(Pin):
    revision: Text


class Bundle(Record):
    schema_id: Literal["trusted-variants/1"] = Field(alias="schema")
    catalog: CatalogPin
    entries: dict[Text, Pin]
    receipts: list[Pin] = []


class Entry(Record):
    arm_id: Text
    display_name: str
    release: Pin
    author_platform: Platform
    substitutions: dict[Text, Text]
    run_command: Annotated[list[str], Field(min_length=1)]


class Release(Record):
    release_version: Text
    qualification: Literal["passed", "failed", "unknown"]
    platforms: dict[Platform, Image | None]
    pins: dict[Text, SHA]


class Receipt(Record):
    author_platform: Platform
    final_image_digest: Image


class Task(Record):
    template_revision: Text
    template: list[dict[str, str | bool]]
    brief: Text
    verifier: dict[Text, SHA]
    question_graph_sha256: SHA
    set_id: Text | None
    inventory_sha256: SHA | None


class Catalog(Record):
    revision: Text
    tasks: dict[Text, dict[Text, Task]]


class Manifest(Record):
    schema_id: Literal["task-variant/1"] = Field(alias="schema")
    arm_id: Text
    split: Text
    canonical_task_id: Text
    catalog_revision: Text
    catalog_sha256: SHA
    template_revision: Text
    release_version: Text
    release_manifest_sha256: SHA
    author_platform: Platform
    final_image_digest: Image | None
    run_command: list[str]
    set_id: Text | None
    inventory_sha256: SHA | None
    instruction_sha256: SHA
    brief_sha256: SHA
    brief_range: list[int]
    substitutions: list[list[int | str]]
    counts: dict[Text, int]
    verifier: dict[Text, SHA]
    question_graph_sha256: SHA
    author_inputs: list[str]
