package com.devassist.backend.controller;

import com.devassist.backend.dto.ContextDnaRequest;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.UriComponentsBuilder;

import java.net.URI;
import java.util.HashMap;
import java.util.Map;

/**
 * Proxies Context DNA profile reads/writes to the AI engine and returns
 * thinking-step lists for the UI animation. All endpoints require a valid
 * Supabase JWT (enforced by SecurityConfig).
 */
@RestController
@RequestMapping("/api/context-dna")
public class ContextDnaController {

    private final RestTemplate restTemplate;

    @Value("${ai.engine.url:http://127.0.0.1:8000}")
    private String aiEngineUrl;

    public ContextDnaController(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    /** Fetch the authenticated user's Context DNA profile. */
    @GetMapping("/profile")
    public ResponseEntity<?> getProfile(Authentication auth) {
        try {
            URI uri = UriComponentsBuilder.fromHttpUrl(aiEngineUrl + "/context-dna/profile")
                    .queryParam("user_email", auth.getName())
                    .build().toUri();
            ResponseEntity<Map> resp = restTemplate.getForEntity(uri, Map.class);
            return ResponseEntity.ok(resp.getBody());
        } catch (Exception e) {
            return ResponseEntity.status(500).body(Map.of("error", e.getMessage()));
        }
    }

    /** Create or update the authenticated user's Context DNA profile. */
    @PutMapping("/profile")
    public ResponseEntity<?> putProfile(@RequestBody ContextDnaRequest body,
                                        Authentication auth) {
        try {
            URI uri = UriComponentsBuilder.fromHttpUrl(aiEngineUrl + "/context-dna/profile")
                    .queryParam("user_email", auth.getName())
                    .build().toUri();

            Map<String, Object> payload = new HashMap<>();
            if (body.displayName()      != null) payload.put("display_name",      body.displayName());
            if (body.role()             != null) payload.put("role",               body.role());
            if (body.goal()             != null) payload.put("goal",               body.goal());
            if (body.skillLevel()       != null) payload.put("skill_level",        body.skillLevel());
            if (body.techStack()        != null) payload.put("tech_stack",         body.techStack());
            if (body.resumeText()       != null) payload.put("resume_text",        body.resumeText());
            if (body.personalizationOn()!= null) payload.put("personalization_on", body.personalizationOn());

            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(payload, headers);
            ResponseEntity<Map> resp = restTemplate.exchange(uri, HttpMethod.PUT, entity, Map.class);
            return ResponseEntity.ok(resp.getBody());
        } catch (Exception e) {
            return ResponseEntity.status(500).body(Map.of("error", e.getMessage()));
        }
    }

    /**
     * Return thinking-step list for the UI animation while the main request runs.
     * Lightweight: only DB queries, no LLM call.
     */
    @GetMapping("/think")
    public ResponseEntity<?> think(@RequestParam(defaultValue = "") String feature,
                                   @RequestParam(defaultValue = "") String query,
                                   Authentication auth) {
        try {
            URI uri = UriComponentsBuilder.fromHttpUrl(aiEngineUrl + "/context-dna/think")
                    .queryParam("user_email", auth.getName())
                    .queryParam("feature", feature)
                    .queryParam("query", query)
                    .build().toUri();
            ResponseEntity<Map> resp = restTemplate.getForEntity(uri, Map.class);
            return ResponseEntity.ok(resp.getBody());
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of("steps",
                    java.util.List.of("Thinking...", "Building personalized response...")));
        }
    }

    /** Return per-feature event counts for the personalization activity grid. */
    @GetMapping("/stats")
    public ResponseEntity<?> getStats(Authentication auth) {
        try {
            URI uri = UriComponentsBuilder.fromHttpUrl(aiEngineUrl + "/context-dna/stats")
                    .queryParam("user_email", auth.getName())
                    .build().toUri();
            ResponseEntity<Map> resp = restTemplate.getForEntity(uri, Map.class);
            return ResponseEntity.ok(resp.getBody() != null ? resp.getBody() : Map.of());
        } catch (Exception e) {
            return ResponseEntity.ok(Map.of());
        }
    }

    /** Record a Context DNA event emitted by any feature. */
    @PostMapping("/event")
    public ResponseEntity<?> recordEvent(@RequestBody Map<String, Object> body,
                                         Authentication auth) {
        try {
            body = new HashMap<>(body);
            body.put("user_email", auth.getName());

            String url = aiEngineUrl + "/context-dna/event";
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(body, headers);
            ResponseEntity<Map> resp = restTemplate.postForEntity(url, entity, Map.class);
            return ResponseEntity.ok(resp.getBody());
        } catch (Exception e) {
            return ResponseEntity.status(500).body(Map.of("error", e.getMessage()));
        }
    }
}
