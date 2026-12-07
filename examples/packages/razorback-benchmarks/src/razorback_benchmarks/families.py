"""Opt-in Harbor dataset families (registered under `razorback.harbor_families`): spider2-dbt and swe-bench-pro."""
from __future__ import annotations

from pathlib import Path

from razorback.harbor_tasks.families import dataset_short_name
from razorback.harbor_tasks.materialize import materialize_harbor_task_view

from razorback_benchmarks.spider2_dbt.harbor_view import materialize_spider2_harbor_task_view
from razorback_benchmarks.swe_bench_pro import SWE_BENCH_PRO_DENY_GLOBS, assert_no_swe_answer_leak


class Spider2DbtFamily:
    name = "spider2-dbt"

    def is_family(self, dataset_ref: str) -> bool:
        return dataset_short_name(dataset_ref) == self.name

    def materialize(self, selected_sources, view_root, view_mode):
        return [
            materialize_spider2_harbor_task_view(source_task_dir=src, view_root=Path(view_root), task_slug=src.name, view_mode=view_mode)
            for src in selected_sources
        ]


class SweBenchProFamily:
    """swe-bench-pro uses the GENERIC materializer with the curated root-anchored deny set and the fail-closed leak scan."""
    name = "swe-bench-pro"

    def is_family(self, dataset_ref: str) -> bool:
        return dataset_short_name(dataset_ref) == self.name

    def materialize(self, selected_sources, view_root, view_mode):
        task_paths = []
        for src in selected_sources:
            view = materialize_harbor_task_view(
                source_task_dir=src,
                view_root=Path(view_root),
                benchmark_kind="swe-bench-pro",
                benchmark_task_id=src.name,
                transform_name="swe-bench-pro-harbor-task-view",
                environment_env={"RAZORBACK_BENCHMARK_KIND": "swe-bench-pro", "RAZORBACK_BENCHMARK_TASK_ID": src.name},
                exclude_globs=SWE_BENCH_PRO_DENY_GLOBS,
                view_mode=view_mode,
            )
            assert_no_swe_answer_leak(view)
            task_paths.append(view)
        return task_paths
