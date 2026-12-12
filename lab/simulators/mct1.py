"""Read routing records emitted by the pinned llama.cpp MCT1 writer."""

from dataclasses import dataclass
from pathlib import Path
import struct

from lab.profiling.trace import read_events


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
    routing_keys: list[tuple[int, str]]


def route_hash(ids):
    value = 0xCBF29CE484222325
    for expert in ids:
        value = ((value ^ expert) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return f"{value:016x}"


def read_mct1(path, *, fingerprint=False):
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
    routing_keys = []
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
        if fingerprint:
            routing_keys.append((layer, route_hash(ids)))
    if not lookups:
        raise ValueError(f"{path}: no lookup records")
    return RoutingTrace(n_layer, default_top_k, tuple(layout), lookups, routing_keys)


def verify_sidecar(trace, path):
    with open(path, encoding="utf-8") as file:
        header, events = read_events(file)
    if header.get("component") != "moe":
        raise ValueError(f"{path}: expected a MoE profile sidecar")
    rows = [event for event in events if event["kind"] == "lookup"]
    if len(rows) != len(trace.lookups):
        raise ValueError(f"{path}: MCT1 and sidecar lookup counts differ")
    for ordinal, (row, (_, experts), (layer, key)) in enumerate(
        zip(rows, trace.lookups, trace.routing_keys, strict=True)
    ):
        if (row.get("routing") is not True or row.get("lookup") != ordinal
                or row["layer"] != layer or row["requests"] != len(experts)
                or row["route_hash"] != key):
            raise ValueError(f"{path}: MCT1 and sidecar differ at lookup {ordinal}")


def read_mct1_pair(calibration_path, evaluation_path, *, sidecars=None):
    if Path(calibration_path).samefile(evaluation_path):
        raise ValueError("use separate MCT1 captures for calibration and evaluation")
    calibration = read_mct1(calibration_path, fingerprint=sidecars is not None)
    evaluation = read_mct1(evaluation_path, fingerprint=sidecars is not None)
    if (calibration.layer_count, calibration.default_top_k, calibration.layout) != (
        evaluation.layer_count, evaluation.default_top_k, evaluation.layout
    ):
        raise ValueError("calibration and evaluation MCT1 layouts differ")
    if sidecars is not None:
        verify_sidecar(calibration, sidecars[0])
        verify_sidecar(evaluation, sidecars[1])
    return [g.expert_sizes() for g in calibration.layout], calibration.lookups, evaluation.lookups
