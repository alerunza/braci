"""Model one lookup with dispatch assignments supplied by the caller."""

from collections.abc import Sequence
from dataclasses import dataclass


def _check_times(*values):
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError("costs must be nonnegative integer nanoseconds")


@dataclass(frozen=True)
class ExpertCost:
    cpu_ns: int
    upload_ns: int
    gpu_ns: int

    def __post_init__(self):
        _check_times(self.cpu_ns, self.upload_ns, self.gpu_ns)


@dataclass(frozen=True)
class LookupCost:
    resident_gpu_ns: int = 0
    upload_overlap_limit_ns: int = 0
    cpu_gpu_overlap_limit_ns: int = 0
    cpu_activation_ns: int = 0
    merge_ns: int = 0

    def __post_init__(self):
        _check_times(self.resident_gpu_ns, self.upload_overlap_limit_ns,
                     self.cpu_gpu_overlap_limit_ns, self.cpu_activation_ns, self.merge_ns)


def modeled_lookup_ns(cpu: Sequence[ExpertCost], gpu: Sequence[ExpertCost], cost: LookupCost) -> int:
    """Serial work within each lane; only the declared overlaps are allowed."""
    cpu_ns = sum(expert.cpu_ns for expert in cpu)
    uploads_ns = sum(expert.upload_ns for expert in gpu)
    gpu_compute_ns = cost.resident_gpu_ns + sum(expert.gpu_ns for expert in gpu)
    # A miss's own upload cannot overlap its dependent GPU compute.
    hidden_upload_ns = min(uploads_ns, cost.resident_gpu_ns, cost.upload_overlap_limit_ns)
    gpu_ns = uploads_ns + gpu_compute_ns - hidden_upload_ns
    hidden_cpu_ns = min(cpu_ns, gpu_ns, cost.cpu_gpu_overlap_limit_ns)
    return (cpu_ns + gpu_ns - hidden_cpu_ns
            + (cost.cpu_activation_ns if cpu else 0)
            + (cost.merge_ns if cpu and (gpu or cost.resident_gpu_ns > 0) else 0))
