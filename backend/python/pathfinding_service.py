import heapq
import json
import math
import sys
import logging
from itertools import count

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)

logger = logging.getLogger(__name__)

FLOOR_TRANSITION_PENALTY = 10.0



# Calculate the heuristic (estimated cost) between two nodes.
# The heuristic is based on the Euclidean distance in 2D space and adds a penalty for floor transitions.
def heuristic(node_a: dict, node_b: dict) -> float:
    logger.debug("Calculating heuristic between node_a=%s and node_b=%s", node_a, node_b)
    dx = float(node_a["coordX"]) - float(node_b["coordX"])
    dy = float(node_a["coordY"]) - float(node_b["coordY"])
    floor_diff = abs(int(node_a["floorNumber"]) - int(node_b["floorNumber"]))
    return math.hypot(dx, dy) + (floor_diff * FLOOR_TRANSITION_PENALTY)


# Reconstruct the path from the came_from dictionary.
# This function traces back from the target node to the start node using the came_from mapping.
# It returns the path as a list of node IDs in the correct order from start to target.
def reconstruct_path(came_from: dict, current_id: int) -> list[int]:
    logger.debug("Reconstructing path from current_id=%s", current_id)
    path = [current_id]
    while current_id in came_from:
        current_id = came_from[current_id]
        path.append(current_id)
    path.reverse()
    logger.debug("Reconstructed path: %s", path)
    return path

# Find the optimal path between two nodes using the A* algorithm.
# The function takes the start and target node IDs, a flag for accessibility, and lists of nodes and edges.
# It returns a list of node IDs representing the optimal path, or an empty list if no
def find_optimal_path(
    start_node_id: int,
    target_node_id: int,
    accessible_only: bool,
    nodes_list: list[dict],
    edges_list: list[dict],
) -> list[int]:
    logger.info("Finding optimal path from start_node_id=%s to target_node_id=%s with accessible_only=%s", start_node_id, target_node_id, accessible_only)
    nodes = {int(n["id"]): n for n in nodes_list}
    adjacency: dict[int, list[dict]] = {nid: [] for nid in nodes}

    for edge in edges_list:
        src = int(edge["sourceNodeId"])
        if src in adjacency:
            adjacency[src].append(edge)

    if start_node_id not in nodes or target_node_id not in nodes:
        logger.warning("Start node ID %s or target node ID %s not found in nodes. Returning empty list.", start_node_id, target_node_id)
        return []

    start_node = nodes[start_node_id]
    target_node = nodes[target_node_id]

    if accessible_only and (
        not start_node.get("isAccessible", True)
        or not target_node.get("isAccessible", True)
    ):
        logger.warning("Start node ID %s or target node ID %s is not accessible. Returning empty list.", start_node_id, target_node_id)
        return []

    if start_node_id == target_node_id:
        logger.info("Start node ID %s is the same as target node ID %s. Returning the start node.", start_node_id, target_node_id)
        return [start_node_id]

    tie_breaker = count()
    open_set = [(heuristic(start_node, target_node), next(tie_breaker), start_node_id)]
    came_from: dict[int, int] = {}
    g_score: dict[int, float] = {start_node_id: 0.0}
    closed_set: set[int] = set()

    logger.info("Starting A* search algorithm.")
    while open_set:
        _, _, current_id = heapq.heappop(open_set)

        if current_id in closed_set:
            logger.debug("Node ID %s already evaluated. Skipping.", current_id)
            continue

        if current_id == target_node_id:
            logger.info("Target node ID %s reached. Reconstructing path.", target_node_id)
            return reconstruct_path(came_from, current_id)

        closed_set.add(current_id)

        for edge in adjacency.get(current_id, []):
            neighbor_id = int(edge["targetNodeId"])
            neighbor = nodes.get(neighbor_id)
            if neighbor is None or neighbor_id in closed_set:
                continue

            if accessible_only and (
                edge.get("requiresStairs", False)
                or not neighbor.get("isAccessible", True)
            ):
                continue

            tentative_g = g_score[current_id] + float(edge["weightDistance"])

            if tentative_g < g_score.get(neighbor_id, float("inf")):
                came_from[neighbor_id] = current_id
                g_score[neighbor_id] = tentative_g
                f_score = tentative_g + heuristic(neighbor, target_node)
                heapq.heappush(open_set, (f_score, next(tie_breaker), neighbor_id))

    logger.warning("No path found from start node ID %s to target node ID %s. Returning empty list.", start_node_id, target_node_id)
    return []



# Main entry point for the pathfinding service.
if __name__ == "__main__":
    logger.info("Starting Pathfinding Service...")
    payload = json.loads(sys.stdin.read())
    result_ids = find_optimal_path(
        start_node_id=int(payload["startNodeId"]),
        target_node_id=int(payload["targetNodeId"]),
        accessible_only=bool(payload.get("accessibleOnly", False)),
        nodes_list=payload["nodes"],
        edges_list=payload["edges"],
    )
    logger.info("Optimal path found: %s", result_ids)
    print(json.dumps({"nodeIds": result_ids}))