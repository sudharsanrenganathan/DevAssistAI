package com.devassist.backend.dto;

public record ContextDnaRequest(
        String displayName,
        String role,
        String goal,
        String skillLevel,
        String techStack,
        String resumeText,
        Boolean personalizationOn
) {}
