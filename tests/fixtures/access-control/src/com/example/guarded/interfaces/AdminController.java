package com.example.guarded.interfaces;

import javax.annotation.security.RolesAllowed;

import org.springframework.security.access.annotation.Secured;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** The three method-security annotations Spring honours, and one operation with none. */
@RestController
@RequestMapping("/admin")
public class AdminController {
    @PreAuthorize("hasRole('ADMIN')")
    @GetMapping("/report")
    public String report() {
        return null;
    }

    @Secured({"ROLE_ADMIN", "ROLE_OPS"})
    @PostMapping("/reset")
    public void reset() {
    }

    @RolesAllowed("ADMIN")
    @DeleteMapping("/{id}")
    public void remove(@PathVariable String id) {
    }

    @GetMapping("/health")
    public String health() {
        return null;
    }
}
