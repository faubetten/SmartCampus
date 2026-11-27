package com.smartcampus.controller;

import com.smartcampus.model.CampusNode;
import com.smartcampus.service.PathfindingService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@RestController
@RequestMapping("/api/navigation")
// Exposes route searches through a small HTTP-specific adapter.
public class NavigationController {

    private final PathfindingService pathfindingService;

    private static final Logger log = LoggerFactory.getLogger(NavigationController.class);

    public NavigationController(PathfindingService pathfindingService) {
        this.pathfindingService = pathfindingService;
    }

    @GetMapping("/route")
    public ResponseEntity<?> getRoute(
            @RequestParam Long startId,
            @RequestParam Long targetId,
            @RequestParam(defaultValue = "false") boolean accessibleOnly) {
        try {
            log.info("Finding route from node {} to node {}.", startId, targetId);
            // The service applies A* and the optional accessibility constraint.
            // Delegate graph search to the service so the controller stays focused on HTTP handling.
            List<CampusNode> route = pathfindingService.findOptimalPath(startId, targetId, accessibleOnly);

            if (route.isEmpty()) {
                // No route satisfies the graph and accessibility constraints.
                log.warn("No route found from node {} to node {} (accessible only: {})", startId, targetId, accessibleOnly);
                return ResponseEntity.notFound().build();
            }
            log.info("Found route from node {} to node {}: {}", startId, targetId, route);
            return ResponseEntity.ok(route);
        } catch (IllegalArgumentException e) {
            // One or both node IDs do not exist — return 400 with an explanatory message
            // so the caller knows to fix the request rather than interpret it as missing resource.
            log.error("Invalid request parameters: startId={}, targetId={}, accessibleOnly={}", startId, targetId, accessibleOnly, e);
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        }
    }
}