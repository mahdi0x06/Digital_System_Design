import sys
import os
import math
import heapq
import multiprocessing
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import List, Dict, Tuple, Set, Optional, Any

class Point:
    __slots__ = ['x', 'y']
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y

class BoundingBox:
    __slots__ = ['xmin', 'ymin', 'xmax', 'ymax']
    def __init__(self, xmin: float, ymin: float, xmax: float, ymax: float):
        self.xmin = xmin
        self.ymin = ymin
        self.xmax = xmax
        self.ymax = ymax

    def intersects(self, other: 'BoundingBox') -> bool:
        return not (self.xmax < other.xmin or self.xmin > other.xmax or
                    self.ymax < other.ymin or self.ymin > other.ymax)

    def contains(self, point: Point) -> bool:
        return self.xmin <= point.x <= self.xmax and self.ymin <= point.y <= self.ymax

class QuadTreeNode:
    __slots__ = ['boundary', 'capacity', 'points', 'children']
    def __init__(self, boundary: BoundingBox, capacity: int = 4):
        self.boundary = boundary
        self.capacity = capacity
        self.points = []
        self.children = []

    def subdivide(self):
        xmid = (self.boundary.xmin + self.boundary.xmax) / 2
        ymid = (self.boundary.ymin + self.boundary.ymax) / 2
        self.children.append(QuadTreeNode(BoundingBox(self.boundary.xmin, self.boundary.ymin, xmid, ymid), self.capacity))
        self.children.append(QuadTreeNode(BoundingBox(xmid, self.boundary.ymin, self.boundary.xmax, ymid), self.capacity))
        self.children.append(QuadTreeNode(BoundingBox(self.boundary.xmin, ymid, xmid, self.boundary.ymax), self.capacity))
        self.children.append(QuadTreeNode(BoundingBox(xmid, ymid, self.boundary.xmax, self.boundary.ymax), self.capacity))

    def insert(self, point: Point, data: Any) -> bool:
        if not self.boundary.contains(point):
            return False
        if len(self.points) < self.capacity and not self.children:
            self.points.append((point, data))
            return True
        if not self.children:
            self.subdivide()
        for child in self.children:
            if child.insert(point, data):
                return True
        return False

    def query(self, range_box: BoundingBox, found: list):
        if not self.boundary.intersects(range_box):
            return
        for p, d in self.points:
            if range_box.contains(p):
                found.append((p, d))
        if self.children:
            for child in self.children:
                child.query(range_box, found)

class Pin:
    __slots__ = ['id', 'x', 'y', 'type', 'net_id', 'is_routed', 'track_assignment']
    def __init__(self, pin_id: str, x: int, y: int, pin_type: str):
        self.id = pin_id
        self.x = x
        self.y = y
        self.type = pin_type
        self.net_id = -1
        self.is_routed = False
        self.track_assignment = None

class Net:
    __slots__ = ['id', 'source', 'sinks', 'bounding_box', 'routed_paths', 'criticality']
    def __init__(self, net_id: int):
        self.id = net_id
        self.source = None
        self.sinks = []
        self.bounding_box = None
        self.routed_paths = []
        self.criticality = 1.0

    def update_bbox(self):
        if not self.source or not self.sinks:
            return
        xs = [self.source.x] + [s.x for s in self.sinks]
        ys = [self.source.y] + [s.y for s in self.sinks]
        margin = 2
        self.bounding_box = BoundingBox(min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)

class RoutingResourceNode:
    __slots__ = ['id', 'x', 'y', 'type', 'capacity', 'occupancy', 'base_cost']
    def __init__(self, node_id: str, x: int, y: int, r_type: str):
        self.id = node_id
        self.x = x
        self.y = y
        self.type = r_type
        self.capacity = 1
        self.occupancy = 0
        self.base_cost = 1.0

class SwitchBox:
    __slots__ = ['x', 'y', 'config', 'internal_edges', 'active_bits']
    def __init__(self, x: int, y: int):
        self.x = x
        self.y = y
        self.config = [0] * 96
        self.internal_edges = defaultdict(list)
        self.active_bits = set()

    def enable_bit(self, bit_name: str):
        mapping = {
            'I00': 0, 'I01': 1, 'I10': 2, 'I11': 3,
            'I20': 4, 'I21': 5, 'I30': 6, 'I31': 7,
            'O00': 8, 'O01': 9, 'O10': 10, 'O11': 11,
            'O20': 12, 'O21': 13, 'O30': 14, 'O31': 15,
        }
        if bit_name in mapping:
            self.config[mapping[bit_name]] = 1
        elif bit_name.startswith('S'):
            r, c = int(bit_name[1]), int(bit_name[2])
            self.config[32 + r * 8 + c] = 1
        elif bit_name.startswith('X'):
            self.config[16 + int(bit_name[1])] = 1
        elif bit_name.startswith('Y'):
            self.config[24 + int(bit_name[1])] = 1
        self.active_bits.add(bit_name)

    def get_hex(self) -> str:
        res = ""
        for i in range(0, 96, 4):
            val = self.config[i]*8 + self.config[i+1]*4 + self.config[i+2]*2 + self.config[i+3]*1
            res += hex(val)[2:]
        return res

class FPGADevice:
    __slots__ = ['width', 'height', 'luts', 'switches', 'nets', 'spatial_index', 'rrg_nodes', 'rrg_edges']
    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.luts = {}
        self.switches = {}
        self.nets = {}
        self.rrg_nodes = {}
        self.rrg_edges = defaultdict(list)
        self.spatial_index = QuadTreeNode(BoundingBox(-1, -1, width + 2, height + 2), 32)

    def add_lut(self, lut_id: int, x: int, y: int, inputs: list):
        self.luts[lut_id] = {'x': x, 'y': y, 'inputs': inputs}
        self.spatial_index.insert(Point(x, y), ('LUT', lut_id))

    def build_switch_matrix(self):
        for x in range(self.width + 2):
            for y in range(self.height + 2):
                self.switches[(x, y)] = SwitchBox(x, y)
                self.spatial_index.insert(Point(x, y), ('SB', (x, y)))

    def register_net(self, net_id: int, src_pin: Pin):
        if net_id not in self.nets:
            self.nets[net_id] = Net(net_id)
        self.nets[net_id].source = src_pin

    def register_sink(self, net_id: int, sink_pin: Pin):
        if net_id in self.nets:
            self.nets[net_id].sinks.append(sink_pin)

    def compile_bboxes(self):
        for net in self.nets.values():
            net.update_bbox()

def parse_routing_input(filepath: str) -> FPGADevice:
    with open(filepath, 'r') as f:
        lines = f.read().splitlines()
    if not lines:
        raise ValueError
    parts = lines[0].split()
    h, w, n = int(parts[0]), int(parts[1]), int(parts[2])
    device = FPGADevice(w, h)
    device.build_switch_matrix()
    
    for i in range(1, n + 1):
        parts = lines[i].split()
        x, y = int(parts[0]), int(parts[1])
        device.add_lut(i, x, y, parts[2:6])
        src_pin = Pin(f"LUT_{i}_OUT", x, y, "OUT")
        
        for pin_idx, inp in enumerate(parts[2:6]):
            if inp.startswith('c'):
                src_net_id = int(inp[1:])
                sink_pin = Pin(f"LUT_{i}_IN_{pin_idx}", x, y, "IN")
                device.register_sink(src_net_id, sink_pin)
                
        device.register_net(i, src_pin)
        
    device.compile_bboxes()
    return device