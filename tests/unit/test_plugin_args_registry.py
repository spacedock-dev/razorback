# ABOUTME: Tests for razorback.spec.plugin_args registry — entry-point discovery
# ABOUTME: + typed re-parsing of HarborBenchmarkBlock.plugin_args via the plugin's Pydantic model.

import importlib.metadata

import pytest
from pydantic import ValidationError

from razorback.spec.plugin_args import (
    PluginArgsRegistry,
    get_plugin_args_model,
)


def test_registry_discovers_dab_plugin_via_entry_point():
    """`razorback.plugin_args` entry-point group resolves a `dab` name."""
    eps = importlib.metadata.entry_points(group="razorback.plugin_args")
    names = {ep.name for ep in eps}
    assert "contract-plugin" in names, (
        f"expected 'contract-plugin' in razorback.plugin_args entry-point group; got {names!r}"
    )


def test_get_plugin_args_model_returns_pydantic_class_for_ade_bench():
    from pydantic import BaseModel

    model_cls = get_plugin_args_model("contract-plugin")
    assert isinstance(model_cls, type)
    assert issubclass(model_cls, BaseModel)


def test_dab_plugin_args_model_validates_batch_mode_literal():
    """The contract-plugin plugin's typed args reject bad workspace_variant values."""
    model_cls = get_plugin_args_model("contract-plugin")
    # Good
    instance = model_cls(batch_mode="per-task", db_type="duckdb")
    assert instance.batch_mode == "per-task"
    # Bad — Literal validation must reject
    with pytest.raises(ValidationError):
        model_cls(batch_mode="ad-hoc")


def test_dab_plugin_args_model_validates_db_type_literal():
    model_cls = get_plugin_args_model("contract-plugin")
    instance = model_cls(db_type="snowflake")
    assert instance.db_type == "snowflake"
    with pytest.raises(ValidationError):
        model_cls(db_type="duckdbb")  # typo


def test_get_plugin_args_model_raises_on_unknown_plugin_name():
    from razorback.spec.plugin_args import PluginNotFoundError

    with pytest.raises(PluginNotFoundError) as exc:
        get_plugin_args_model("nonexistent-plugin")
    assert "nonexistent-plugin" in str(exc.value)


def test_registry_caches_resolution():
    """Two calls return the same class object (entry-point loader runs once)."""
    a = get_plugin_args_model("contract-plugin")
    b = get_plugin_args_model("contract-plugin")
    assert a is b


def test_registry_class_lists_known_plugins():
    """PluginArgsRegistry.known_plugins() returns the discovered entry-point names."""
    registry = PluginArgsRegistry()
    known = registry.known_plugins()
    assert "contract-plugin" in known
