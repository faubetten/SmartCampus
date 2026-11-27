package com.smartcampus.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

// Executes Python scripts with JSON input and output, handling errors and process management.
@Component
public class PythonRunner {

    private static final Logger log = LoggerFactory.getLogger(PythonRunner.class);

    private final ObjectMapper objectMapper;
    private final String pythonCommand;
    private final String scriptsDir;

    public PythonRunner(
            ObjectMapper objectMapper,
            @Value("${python.command:python3}") String pythonCommand,
            @Value("${python.scripts.dir:python}") String scriptsDir) {
        this.objectMapper = objectMapper;
        this.pythonCommand = pythonCommand;
        this.scriptsDir = scriptsDir;
    }

    public <T> T run(String scriptName, Object inputPayload, Class<T> responseType) {
        Path scriptPath = Path.of(scriptsDir, scriptName);
        ProcessBuilder pb = new ProcessBuilder(pythonCommand, scriptPath.toString());

        try {
            Process process = pb.start();

            // Read stderr concurrently to prevent pipe deadlocks on verbose logs
            CompletableFuture<String> stderrFuture = CompletableFuture.supplyAsync(() -> {
                try {
                    return new String(process.getErrorStream().readAllBytes(), StandardCharsets.UTF_8);
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            });


            // Write JSON payload to stdin and close it so Python receives EOF
            String jsonInput = objectMapper.writeValueAsString(inputPayload);
            try (OutputStream os = process.getOutputStream()) {
                os.write(jsonInput.getBytes(StandardCharsets.UTF_8));
                os.flush();
            }

            String stdout = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            int exitCode = process.waitFor();
            String stderr = stderrFuture.join();
            
            // Forward Python logs to Spring Boot / Docker logs
            if (!stderr.isBlank()) {
                for (String line : stderr.split("\\R")) {
                    if (!line.isBlank()) {
                        if (exitCode == 0) {
                            log.info("[Python:{}] {}", scriptName, line);
                        } else {
                            log.error("[Python:{}] {}", scriptName, line);
                        }
                    }
                }
            }

            if (exitCode != 0) {
                throw new RuntimeException("Python script " + scriptName + " failed (exit " + exitCode + "): " + stderr);
            }

            return objectMapper.readValue(stdout, responseType);
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw new RuntimeException("Failed to execute Python script " + scriptName, e);
        }
    }
}