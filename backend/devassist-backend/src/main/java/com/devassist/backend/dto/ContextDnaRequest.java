package com.devassist.backend.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ContextDnaRequest(
        @JsonProperty("display_name")       String displayName,
        String role,
        String goal,
        @JsonProperty("skill_level")        String skillLevel,
        @JsonProperty("tech_stack")         String techStack,
        @JsonProperty("resume_text")        String resumeText,
        @JsonProperty("personalization_on") Boolean personalizationOn
) {}
