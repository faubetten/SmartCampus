package com.smartcampus.service;

import com.smartcampus.model.CampusEdge;
import com.smartcampus.model.CampusNode;
import com.smartcampus.repository.CampusEdgeRepository;
import com.smartcampus.repository.CampusNodeRepository;
import org.springframework.stereotype.Service;

import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Service
public class PathfindingService {

    private final CampusNodeRepository campusNodeRepository;
    private final CampusEdgeRepository campusEdgeRepository;
    private final PythonRunner pythonRunner;
    
    private static final Logger log = LoggerFactory.getLogger(PathfindingService.class);

    public PathfindingService(
            CampusNodeRepository campusNodeRepository,
            CampusEdgeRepository campusEdgeRepository,
            PythonRunner pythonRunner) {
        this.campusNodeRepository = campusNodeRepository;
        this.campusEdgeRepository = campusEdgeRepository;
        this.pythonRunner = pythonRunner;
    }

    private record RouteResult(List<Long> nodeIds) {}

    public List<CampusNode> findOptimalPath(Long startNodeId, Long targetNodeId, boolean accessibleOnly) {
        List<CampusNode> allNodes = campusNodeRepository.findAll();
        List<CampusEdge> allEdges = campusEdgeRepository.findAll();

        log.info("Finding optimal path from {} to {} (accessible only: {})", startNodeId, targetNodeId, accessibleOnly);
        Map<String, Object> payload = Map.of(
                "startNodeId", startNodeId,
                "targetNodeId", targetNodeId,
                "accessibleOnly", accessibleOnly,
                "nodes", allNodes,
                "edges", allEdges
        );

        RouteResult result = pythonRunner.run("pathfinding_service.py", payload, RouteResult.class);
        if (result == null || result.nodeIds() == null || result.nodeIds().isEmpty()) {
            log.warn("No optimal path found from {} to {} (accessible only: {})", startNodeId, targetNodeId, accessibleOnly);
            return Collections.emptyList();
        }

        Map<Long, CampusNode> nodeMap = allNodes.stream()
                .collect(Collectors.toMap(CampusNode::getId, Function.identity()));

        log.info("Found optimal path: {}", result.nodeIds());
        return result.nodeIds().stream()
                .map(nodeMap::get)
                .filter(Objects::nonNull)
                .collect(Collectors.toList());
    }
}