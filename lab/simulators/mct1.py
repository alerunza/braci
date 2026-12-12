"""Read routing records emitted by the pinned llama.cpp MCT1 writer."""

from dataclasses import dataclass
from pathlib import Path
import struct


MAX_EXPERT_KEYS = 1_000_000


@dataclass(frozen=True)
class GroupLayout:
    device: int
    layers: tuple[int, ...]
    experts_per_layer: int
    tensor_bytes: tuple[int, ...]

    def expert_sizes(self):
        return (sum(self.tensor_bytes),) * (len(self.layers) * self.experts_per_layer)


@dataclass(frozen=True)
class RoutingTrace:
    layer_count: int
    default_top_k: int
    layout: tuple[GroupLayout, ...]
    lookups: list[tuple[int, tuple[int, ...]]]


def read_mct1(path):
    data = Path(path).read_bytes()
    if data[:4] != b"MCT1":
        raise ValueError(f"{path}: invalid MCT1 magic")
    offset = 4

    def take(fmt):
        nonlocal offset
        fmt = "<" + fmt
        end = offset + struct.calcsize(fmt)
        if end > len(data):
            raise ValueError(f"{path}: truncated MCT1 field at byte {offset}")
        fields = struct.unpack_from(fmt, data, offset)
        offset = end
        return fields

    n_layer, default_top_k, n_groups = take("3I")
    if min(n_layer, default_top_k, n_groups) <= 0 or n_groups > n_layer:
        raise ValueError(f"{path}: invalid MCT1 header")
    layout = []
    layers = {}
    expert_keys = 0
    for group in range(n_groups):
        device, n_expert, count = take("3I")
        if not n_expert or not 1 <= count <= n_layer:
            raise ValueError(f"{path}: invalid MCT1 group dimensions")
        expert_keys += count * n_expert
        if expert_keys > MAX_EXPERT_KEYS:
            raise ValueError(f"{path}: MCT1 expert key limit exceeded")
        group_layers = take(f"{count}I")
        take("2d3Q")  # Device splits, footprint and alignment.
        (n_tensors,) = take("I")
        tensor_bytes = take(f"{n_tensors}Q")
        if not tensor_bytes or min(tensor_bytes) == 0:
            raise ValueError(f"{path}: invalid tensor sizes")
        for index, layer in enumerate(group_layers):
            if layer >= n_layer or layer in layers:
                raise ValueError(f"{path}: invalid or duplicate layer {layer}")
            layers[layer] = (group, index * n_expert, n_expert)
        layout.append(GroupLayout(device, group_layers, n_expert, tensor_bytes))
    if len({g.device for g in layout}) != 1:
        raise ValueError(f"{path}: MCT1 replay requires one device budget")

    lookups = []
    while offset < len(data):
        layer, top_k, count = take("3i")
        if layer not in layers or not 0 < top_k <= count or count % top_k:
            raise ValueError(f"{path}: invalid lookup dimensions")
        group, base, n_expert = layers[layer]
        ids = take(f"{count}i")
        if top_k > n_expert or min(ids) < 0 or max(ids) >= n_expert:
            raise ValueError(f"{path}: invalid expert index or top-k")
        distinct = tuple(base + expert for expert in dict.fromkeys(ids))
        lookups.append((group, distinct))
    if not lookups:
        raise ValueError(f"{path}: no lookup records")
    return RoutingTrace(n_layer, default_top_k, tuple(layout), lookups)


def read_mct1_pair(calibration_path, evaluation_path):
    if Path(calibration_path).samefile(evaluation_path):
        raise ValueError("use separate MCT1 captures for calibration and evaluation")
    calibration = read_mct1(calibration_path)
    evaluation = read_mct1(evaluation_path)
    if (calibration.layer_count, calibration.default_top_k, calibration.layout) != (
        evaluation.layer_count, evaluation.default_top_k, evaluation.layout
    ):
        raise ValueError("calibration and evaluation MCT1 layouts differ")
    return [g.expert_sizes() for g in calibration.layout], calibration.lookups, evaluation.lookups
