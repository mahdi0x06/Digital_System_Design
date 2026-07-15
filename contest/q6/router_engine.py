import heapq
from collections import defaultdict
from fpga_core import RoutingResourceNode

class RRGBuilder:
    __slots__ = ['device', 'nodes', 'edges']
    
    def __init__(self, device):
        self.device = device
        self.nodes = device.rrg_nodes
        self.edges = device.rrg_edges

    def build(self):
        self._build_wire_segments()
        self._build_switch_internals()
        self._build_lut_connections()

    def _add_node(self, node_id, x, y, n_type):
        if node_id not in self.nodes:
            self.nodes[node_id] = RoutingResourceNode(node_id, x, y, n_type)
        return self.nodes[node_id]

    def _add_edge(self, src_id, dst_id, cost, edge_type):
        self.edges[src_id].append((dst_id, cost, edge_type))

    def _build_wire_segments(self):
        for x in range(self.device.width + 2):
            for y in range(self.device.height + 2):
                for track in range(8):
                    x_node = f"X_{x}_{y}_{track}"
                    y_node = f"Y_{x}_{y}_{track}"
                    self._add_node(x_node, x, y, "CHANX")
                    self._add_node(y_node, x, y, "CHANY")
        
        for x in range(self.device.width + 1):
            for y in range(self.device.height + 2):
                for track in range(8):
                    if track >= 4:
                        src = f"X_{x+1}_{y}_{track-4}"
                        dst = f"X_{x}_{y}_{track}"
                        self._add_edge(src, dst, 1.0, "WIRE_X_L")
                    else:
                        src = f"X_{x}_{y}_{track+4}"
                        dst = f"X_{x+1}_{y}_{track}"
                        self._add_edge(src, dst, 1.0, "WIRE_X_R")

        for x in range(self.device.width + 2):
            for y in range(self.device.height + 1):
                for track in range(8):
                    if track >= 4:
                        src = f"Y_{x}_{y+1}_{track-4}"
                        dst = f"Y_{x}_{y}_{track}"
                        self._add_edge(src, dst, 1.0, "WIRE_Y_D")
                    else:
                        src = f"Y_{x}_{y}_{track+4}"
                        dst = f"Y_{x}_{y+1}_{track}"
                        self._add_edge(src, dst, 1.0, "WIRE_Y_U")

    def _build_switch_internals(self):
        for x in range(self.device.width + 2):
            for y in range(self.device.height + 2):
                for i in range(8):
                    for j in range(8):
                        x_node = f"X_{x}_{y}_{i}"
                        y_node = f"Y_{x}_{y}_{j}"
                        self._add_edge(x_node, y_node, 5.0, f"S{i}{j}")
                        self._add_edge(y_node, x_node, 5.0, f"S{i}{j}")

    def _build_lut_connections(self):
        for lut_id, lut_data in self.device.luts.items():
            lx, ly = lut_data['x'], lut_data['y']
            out_node = f"LUT_{lut_id}_OUT"
            self._add_node(out_node, lx, ly, "OPIN")
            
            self._add_edge(out_node, f"X_{lx}_{ly}_7", 2.0, "I21")
            self._add_edge(out_node, f"Y_{lx}_{ly}_7", 2.0, "I20")
            self._add_edge(out_node, f"X_{lx+1}_{ly}_0", 2.0, "I31")
            self._add_edge(out_node, f"Y_{lx+1}_{ly}_7", 2.0, "I30")
            self._add_edge(out_node, f"X_{lx}_{ly+1}_7", 2.0, "I11")
            self._add_edge(out_node, f"Y_{lx}_{ly+1}_0", 2.0, "I10")
            self._add_edge(out_node, f"X_{lx+1}_{ly+1}_0", 2.0, "I01")
            self._add_edge(out_node, f"Y_{lx+1}_{ly+1}_0", 2.0, "I00")

            for p_idx in range(4):
                in_node = f"LUT_{lut_id}_IN_{p_idx}"
                self._add_node(in_node, lx, ly, "IPIN")
            
            self._add_edge(f"X_{lx}_{ly}_7", f"LUT_{lut_id}_IN_0", 2.0, "O21")
            self._add_edge(f"X_{lx}_{ly-1}_7", f"LUT_{lut_id}_IN_1", 2.0, "O11")
            self._add_edge(f"Y_{lx}_{ly}_7", f"LUT_{lut_id}_IN_2", 2.0, "O20")
            self._add_edge(f"Y_{lx-1}_{ly}_7", f"LUT_{lut_id}_IN_3", 2.0, "O30")
            self._add_edge(f"X_{lx-1}_{ly}_0", f"LUT_{lut_id}_IN_0", 2.0, "O31")
            self._add_edge(f"X_{lx-1}_{ly-1}_0", f"LUT_{lut_id}_IN_1", 2.0, "O01")
            self._add_edge(f"Y_{lx}_{ly-1}_0", f"LUT_{lut_id}_IN_2", 2.0, "O10")
            self._add_edge(f"Y_{lx-1}_{ly-1}_0", f"LUT_{lut_id}_IN_3", 2.0, "O00")

class GlobalRouter:
    __slots__ = ['device', 'history_cost', 'present_cost', 'net_paths', 'max_iter']
    
    def __init__(self, device, max_iter=60):
        self.device = device
        self.history_cost = defaultdict(float)
        self.present_cost = defaultdict(int)
        self.net_paths = {}
        self.max_iter = max_iter

    def _heuristic(self, u_id, v_id):
        u = self.device.rrg_nodes[u_id]
        v = self.device.rrg_nodes[v_id]
        return abs(u.x - v.x) + abs(u.y - v.y)

    def route_nets(self):
        sorted_nets = sorted(
            self.device.nets.values(),
            key=lambda n: n.bounding_box.xmax - n.bounding_box.xmin + n.bounding_box.ymax - n.bounding_box.ymin,
            reverse=True
        )
        
        for iteration in range(self.max_iter):
            conflicts = 0
            for net in sorted_nets:
                if net.id in self.net_paths:
                    for node_id, edge_type in self.net_paths[net.id]:
                        self.present_cost[node_id] -= 1
                        if edge_type:
                            self.present_cost[edge_type] -= 1
                    del self.net_paths[net.id]
                
                src_node = f"LUT_{net.source.id}_OUT"
                routed_nodes = {src_node}
                current_path = []
                
                for sink in net.sinks:
                    target_node = sink.id
                    pq = []
                    g_score = {}
                    came_from = {}
                    
                    for rn in routed_nodes:
                        g_score[rn] = 0
                        came_from[rn] = None
                        heapq.heappush(pq, (self._heuristic(rn, target_node), 0, rn))
                    
                    found = False
                    while pq:
                        f, g, curr = heapq.heappop(pq)
                        if curr == target_node:
                            found = True
                            break
                        
                        if g > g_score.get(curr, float('inf')):
                            continue
                            
                        for nxt, base_cost, edge_type in self.device.rrg_edges[curr]:
                            p_cost = self.present_cost[nxt] * 500
                            h_cost = self.history_cost[nxt] * 100
                            e_p_cost = self.present_cost.get(edge_type, 0) * 500 if edge_type else 0
                            e_h_cost = self.history_cost.get(edge_type, 0) * 100 if edge_type else 0
                            
                            edge_cost = base_cost + p_cost + h_cost + e_p_cost + e_h_cost
                            if nxt in routed_nodes:
                                edge_cost = 0.0
                                
                            new_g = g + edge_cost
                            if new_g < g_score.get(nxt, float('inf')):
                                g_score[nxt] = new_g
                                came_from[nxt] = (curr, edge_type)
                                heapq.heappush(pq, (new_g + self._heuristic(nxt, target_node), new_g, nxt))
                    
                    if found:
                        path = []
                        curr = target_node
                        while came_from.get(curr):
                            parent, edge_type = came_from[curr]
                            path.append((curr, edge_type))
                            curr = parent
                        path.reverse()
                        
                        for nxt, edge_type in path:
                            if nxt not in routed_nodes and not nxt.startswith("LUT_IN"):
                                routed_nodes.add(nxt)
                                current_path.append((nxt, edge_type))
                                self.present_cost[nxt] += 1
                                if edge_type:
                                    self.present_cost[edge_type] += 1
                
                self.net_paths[net.id] = current_path
            
            for key, count in self.present_cost.items():
                if count > 1:
                    conflicts += 1
                    self.history_cost[key] += 1.5
            
            if conflicts == 0:
                break
        
        return self.net_paths